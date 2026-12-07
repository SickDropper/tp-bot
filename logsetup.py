# -*- coding: utf-8 -*-
import sys
from pathlib import Path

PLIK = Path("logs") / "bot.log"
MAX = 8 * 1024 * 1024


class _Tee:
    def __init__(self, *strumienie):
        self.strumienie = strumienie

    def write(self, dane):
        for s in self.strumienie:
            try:
                s.write(dane)
            except Exception:
                pass

    def flush(self):
        for s in self.strumienie:
            try:
                s.flush()
            except Exception:
                pass

    def isatty(self):
        return False


def setup():
    PLIK.parent.mkdir(exist_ok=True)
    if PLIK.exists() and PLIK.stat().st_size > MAX:
        for i in range(4, 0, -1):
            stare = PLIK.with_suffix(".log." + str(i))
            if stare.exists():
                stare.replace(PLIK.with_suffix(".log." + str(i + 1)))
        PLIK.replace(PLIK.with_suffix(".log.1"))
    plik = open(PLIK, "a", encoding="utf-8", buffering=1)
    sys.stdout = _Tee(sys.__stdout__, plik)
    sys.stderr = _Tee(sys.__stderr__, plik)
    return plik


def get(name):
    return name
