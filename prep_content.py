# -*- coding: utf-8 -*-
"""Krotkie teksty na opinie przygotowawcze. Bank per jezyk."""
import json
import random
from collections import deque

import config

_BANK = None
_OST = {}


def _load():
    global _BANK
    if _BANK is None:
        with open(config.PREP_BANK, encoding="utf-8") as f:
            _BANK = json.load(f)
    return _BANK


def bank():
    try:
        return _load()
    except Exception:
        return {}


def pick(lang, rnd=None):
    rnd = rnd or random
    klucz = (lang or "").lower()
    b = _load()
    pula = b.get(klucz) or b.get("default") or []
    if not pula:
        raise RuntimeError("brak tekstow prep dla jezyka " + klucz)
    ost = _OST.setdefault(klucz, deque(maxlen=6))
    swieze = [c for c in pula if c["text"] not in ost] or pula
    c = dict(rnd.choice(swieze))
    ost.append(c["text"])
    c["stars"] = rnd.choices([5, 4], weights=[80, 20])[0]
    c["days_back"] = rnd.randint(1, 7)
    c["incentivized"] = False
    c["h"] = ""
    return c
