import json
import random

import config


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


def stars(rnd=None):
    rnd = rnd or random
    return rnd.choices([5, 4, 3], weights=[70, 20, 10])[0]


def quota(target, tygodniowo=15):
    return min(tygodniowo, len(BANK.get(str(target["nr"]), [])))


def pick(target, used, rnd=None):
    rnd = rnd or random
    want = target["market"]["lang"]
    wpisy = BANK.get(str(target["nr"]), [])
    if not wpisy:
        raise ContentExhausted(target["nr"])
    w_jezyku = [c for c in wpisy if c.get("lang") == want]
    if not w_jezyku:
        raise WrongLanguage("target " + str(target["nr"])
                            + ": brak wpisow w jezyku " + want)
    pool = [c for c in w_jezyku if c["h"] not in used]
    if not pool:
        raise ContentExhausted(target["nr"])
    return rnd.choice(pool)
