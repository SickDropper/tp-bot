# -*- coding: utf-8 -*-
"""Dobor tresci: bank per target, globalny limit n-gramow, mieszanie dlugosci."""
import json
import random
import re
import zlib

import config

WORD_RE = re.compile(r"[\wąćęłńóśźżĄĆĘŁŃÓŚŹŻ]+")
EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF]")
JACCARD = 0.55
LEN_BUCKETS = ((18, 55), (55, 110), (110, 180))
STAR_W = ((5, 60), (4, 25), (3, 12), (2, 3))
STAR_PREF = {5: 60, 4: 25, 3: 12, 2: 3}
TITLE_MIN, TITLE_MAX = 3, 5


class ContentExhausted(Exception):
    pass


class WrongLanguage(Exception):
    pass


def _load():
    try:
        with open(config.CONTENT_BANK, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        raise SystemExit("brak pliku banku: " + config.CONTENT_BANK)


BANK = _load()


def words(text):
    return WORD_RE.findall(text.lower())


def open5(text):
    return " ".join(words(text)[:5])


def open4(text):
    return " ".join(words(text)[:4])


def sig(text):
    w = words(text)
    if len(w) < 2:
        return []
    return sorted({zlib.crc32((w[i] + " " + w[i + 1]).encode())
                   for i in range(len(w) - 1)})


def tri(text):
    w = words(text)
    if len(w) < 3:
        return []
    return sorted({zlib.crc32((w[i] + " " + w[i + 1] + " " + w[i + 2]).encode())
                   for i in range(len(w) - 2)})


def _counts(seen):
    """Czestosc trigramow i openerow w calym banku wyslanym."""
    tri_f, open_f = {}, set()
    for v in seen.values():
        if not isinstance(v, dict):
            continue
        for t in v.get("tri") or []:
            tri_f[t] = tri_f.get(t, 0) + 1
        if v.get("open5"):
            open_f.add(" ".join(str(v["open5"]).split()[:4]))
    return tri_f, open_f


def unique(text, seen, tri_f=None, open_f=None):
    if open4(text) in (open_f or ()):
        return False
    o = open5(text)
    s = set(sig(text))
    for v in seen.values():
        if not isinstance(v, dict):
            continue
        if v.get("open5") == o:
            return False
        other = v.get("sig") or []
        if isinstance(other, str):
            try:
                other = json.loads(other)
            except Exception:
                other = []
        if isinstance(other, str) or not isinstance(other, (list, set)):
            continue
        other = set(other)
        if not s or not other:
            continue
        if len(s & other) / len(s | other) >= JACCARD:
            return False
    if tri_f:
        limit = getattr(config, "MAX_TRI_REUSE", 3)
        for t in set(tri(text)):
            if tri_f.get(t, 0) >= limit:
                return False
    return True


def stars(rnd=None):
    rnd = rnd or random
    return rnd.choices([s for s, _ in STAR_W], weights=[w for _, w in STAR_W])[0]


def _star(hist, recent, rnd):
    """Gwiazdka dopasowana do profilu: uzupelnia braki w rozkladzie."""
    if not hist:
        return stars(rnd)
    total = sum(hist.values()) or 1
    luki = []
    for gw, pref in STAR_PREF.items():
        udzial = hist.get(gw, 0) / total * 100
        luki.append((pref - udzial, gw))
    luki.sort(reverse=True)
    wybor = [gw for _, gw in luki[:2] if _ > -8] or [stars(rnd)]
    star = rnd.choice(wybor)
    if recent and len(recent) >= 2 and recent[0] == recent[1] == star:
        inne = [g for g in (5, 4, 3, 2) if g != star]
        star = rnd.choice(inne)
    return star


def _title_ok(tytul, tekst):
    w = words(tytul or "")
    if not (TITLE_MIN <= len(w) <= TITLE_MAX):
        return False
    if open4(tytul) == open4(tekst):
        return False
    if "," in (tytul or "") or " - " in (tytul or ""):
        return False
    return True


def _tytul(c, rnd):
    if _title_ok(c.get("title"), c["text"]):
        return c["title"]
    w = words(c["text"])
    for n in (5, 4, 6, 3):
        if len(w) >= n:
            return " ".join(w[:n]).replace(",", "").capitalize()
    return "Opinia"


def _wybierz(tier, rnd, seen, tri_f, open_f):
    pula = [c for c in tier if unique(c["text"], seen, tri_f, open_f)] or tier
    c = dict(rnd.choice(pula))
    c["text"] = re.sub(r"\s+", " ", c["text"]).strip()
    c["title"] = _tytul(c, rnd)
    c["sig"] = sig(c["text"])
    c["tri"] = tri(c["text"])
    c["open5"] = open5(c["text"])
    return c


def _wolny(h, seen, nr):
    v = seen.get(h)
    if v is None:
        return True
    if isinstance(v, dict) and v.get("burnt"):
        return v.get("nr") != nr
    return False


def pick(target, seen, recent=None, rnd=None, hist=None):
    rnd = rnd or random
    want_lang = (target.get("market") or {}).get("lang")
    wpisy = BANK.get(str(target["nr"]), [])
    if not wpisy:
        raise ContentExhausted(target["nr"])

    if want_lang and any(c.get("lang") for c in wpisy):
        w_lang = [c for c in wpisy if c.get("lang") == want_lang]
        if w_lang:
            wpisy = w_lang

    tri_f, open_f = _counts(seen)
    pula = [c for c in wpisy
            if _wolny(c["h"], seen, target["nr"])
            and unique(c["text"], seen, tri_f, open_f)]
    if not pula:
        pula = [c for c in wpisy if _wolny(c["h"], seen, target["nr"])]
    if not pula:
        pula = [c for c in wpisy if c["h"] not in seen]
    if not pula:
        raise ContentExhausted(target["nr"])

    lo, hi = LEN_BUCKETS[rnd.randrange(len(LEN_BUCKETS))]
    dlug = [c for c in pula if lo <= len(words(c["text"])) <= hi]
    pula = dlug or pula

    star = _star(hist or {}, recent or [], rnd)
    for want in (star, 4, None):
        tier = [c for c in pula if want is None or c.get("stars") == want]
        if tier:
            return _wybierz(tier, rnd, seen, tri_f, open_f)
    return _wybierz(pula, rnd, seen, tri_f, open_f)
