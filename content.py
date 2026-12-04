import json
import random
import re
import zlib

import config

BANDS = (("s", 25), ("m", 75))
STAR_W = ((5, 70), (4, 22), (3, 6), (2, 2))
S_MAX = 12
JACCARD = 0.55

WORD_RE = re.compile(r"[\wąćęłńóśźżĄĆĘŁŃÓŚŹŻ]+")


class ContentExhausted(Exception):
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
        if v["open5"] == o:
            return False
        try:
            other = set(json.loads(v["sig"]))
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


def pick(target, seen, rnd=None):
    rnd = rnd or random
    pool = [c for c in BANK.get(str(target["nr"]), []) if c["h"] not in seen]
    if not pool:
        raise ContentExhausted(target["nr"])

    star = stars(rnd)
    want = rnd.choices([b for b, _ in BANDS], weights=[w for _, w in BANDS])[0]

    for want_star, want_band in ((star, want), (star, None), (None, want), (None, None)):
        tier = [c for c in pool
                if (want_star is None or c.get("stars") == want_star)
                and (want_band is None or band(c["text"]) == want_band)]
        if tier:
            c = dict(rnd.choice(tier))
            c["sig"] = json.dumps(sig(c["text"]))
            c["open5"] = open5(c["text"])
            return c
    c = dict(rnd.choice(pool))
    c["sig"] = json.dumps(sig(c["text"]))
    c["open5"] = open5(c["text"])
    return c
