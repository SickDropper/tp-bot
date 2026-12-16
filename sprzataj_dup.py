# -*- coding: utf-8 -*-
"""Usuwa duplikaty blokow po wielokrotnym uruchomieniu napraw_prep.py."""
import py_compile
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent

CFG = '''PREP = os.getenv("PREP", "1") == "1"
PREP_STRICT = os.getenv("PREP_STRICT", "1") == "1"
MAIN_AFTER_PREP_H = (float(os.getenv("MAIN_AFTER_PREP_MIN", "12")),
                     float(os.getenv("MAIN_AFTER_PREP_MAX", "48")))
PREP_TRIES_MAX = int(os.getenv("PREP_TRIES_MAX", "3"))
PREP_PER_CYCLE = int(os.getenv("PREP_PER_CYCLE", "2"))
PREP_BANK = _abs("content_prep.json")
PREP_TARGETS = _abs("data/prep.json")
'''
NAGL = "async def przygotowuj(pool, targets):"
DOLEWAJ = "async def dolewaj_warm(pool, targets):"
PREP_READY = "def prep_ready(limit=1):"
PRUNE = "def prune_warm(keep_days=10):"


def _config(s):
    n = s.count(CFG)
    if n < 2:
        return s, 0
    i = s.index(CFG)
    return (s[:i + len(CFG)] + s[i + len(CFG):].replace(CFG, "")), n - 1


def _span(s, start, stop):
    if s.count(start) < 2:
        return s, 0
    a, b = s.index(start), s.rindex(stop)
    tresc = s[a:b].split(stop)[0].rstrip() + "\n\n\n"
    return s[:a] + tresc + s[b:], s.count(start) - 1


def main():
    plany = (("config.py", _config),
             ("scheduler.py", lambda s: _span(s, NAGL, DOLEWAJ)),
             ("db.py", lambda s: _span(s, PREP_READY, PRUNE)))
    for plik, fn in plany:
        p = ROOT / plik
        s = p.read_text(encoding="utf-8")
        nowe, ile = fn(s)
        if not ile:
            print(plik, "- bez duplikatow")
            continue
        shutil.copy2(p, p.with_suffix(p.suffix + ".przed-dup.bak"))
        p.write_text(nowe, encoding="utf-8")
        print(plik, "- usunieto", ile, "duplikat(ow)")
    for plik in ("config.py", "db.py", "scheduler.py"):
        py_compile.compile(str(ROOT / plik), doraise=True)
        print(plik, "skladnia OK")


if __name__ == "__main__":
    main()
