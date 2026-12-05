import json
import random
import re
import zlib

import config

BANDS = (("s", 40), ("m", 999))
STAR_W = ((5, 83), (4, 11), (3, 6))
S_MAX = 40
JACCARD = 0.55

WORD_RE = re.compile(r"[\wąćęłńóśźżĄĆĘŁŃÓŚŹŻ]+")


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


def band(text):
    return "s" if len(words(text)) <= S_MAX else "m"


def open5(text):
    return " ".join(words(text)[:5])


def sig(text):
    w = words(text)
    if len(w) < 2:
        return []
    return sorted({zlib.crc32((w[i] + " " + w[i + 1]).encode()) for i in range(len(w) - 1)})


def unique(text, seen):
    o = open5(text)
    s = set(sig(text))
    for v in seen.values():
        if not isinstance(v, dict):
            continue
        if v.get("open5") == o:
            return False
        try:
            other = set(v.get("sig") or [])
        except Exception:
            continue
        if not s or not other:
            continue
        if len(s & other) / len(s | other) >= JACCARD:
            return False
    return True


def stars(rnd=None):
    rnd = rnd or random
    return rnd.choices([s for s, _ in STAR_W], weights=[w for _, w in STAR_W])[0]


def _wybierz(tier, rnd):
    c = dict(rnd.choice(tier))
    c["sig"] = sig(c["text"])
    c["open5"] = open5(c["text"])
    return c


def pick(target, seen, recent=None, rnd=None):
    """recent to gwiazdki z ostatnich dni na tej domenie."""
    rnd = rnd or random
    want_lang = (target.get("market") or {}).get("lang")
    wpisy = BANK.get(str(target["nr"]), [])
    if not wpisy:
        raise ContentExhausted(target["nr"])

    if want_lang and any(c.get("lang") for c in wpisy):
        wpisy = [c for c in wpisy if c.get("lang") == want_lang]
        if not wpisy:
            raise WrongLanguage(str(target["nr"]) + " " + str(want_lang))

    pool = [c for c in wpisy if c["h"] not in seen and unique(c["text"], seen)]
    if not pool:
        pool = [c for c in wpisy if c["h"] not in seen]
    if not pool:
        raise ContentExhausted(target["nr"])

    star = stars(rnd)
    if recent is not None and len(recent) >= 2 and 4 not in recent:
        star = 4

    for want_star in (star, 4, None):
        tier = [c for c in pool if want_star is None or c.get("stars") == want_star]
        if tier:
            return _wybierz(tier, rnd)
    return _wybierz(pool, rnd)
