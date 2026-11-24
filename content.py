import json, random
from pathlib import Path

BANK_PATH = Path("content_bank.json")
BANK = json.loads(BANK_PATH.read_text("utf-8")) if BANK_PATH.exists() else {}


class ContentExhausted(Exception):
    pass


def stars(rnd=None):
    rnd = rnd or random
    return rnd.choices([5, 4, 3], weights=[70, 20, 10])[0]


def pick(target, used, rnd=None):
    rnd = rnd or random
    pool = [c for c in BANK.get(str(target["nr"]), []) if c["h"] not in used]
    if not pool:
        raise ContentExhausted(target["nr"])
    return rnd.choice(pool)
