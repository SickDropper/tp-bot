# -*- coding: utf-8 -*-
"""Akceptuj tylko mail logowania - reszte pomijaj i czekaj dalej.

python napraw_kod2.py --dry
python napraw_kod2.py
"""
import py_compile
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DRY = "--dry" in sys.argv
BAK = ".przed-kodem2.bak"


def main():
    p = ROOT / "mailbox.py"
    old = '''                    temat = parsed.get("Subject") or ""
                    kod = ""'''
    new = '''                    temat = parsed.get("Subject") or ""
                    if not any(k in temat.lower()
                               for k in ("log in", "zaloguj", "anmeld")):
                        continue
                    kod = ""'''
    s = p.read_text(encoding="utf-8")
    if new in s:
        print("juz poprawione")
        return
    if old not in s:
        raise SystemExit("NIE ZNALEZIONO bloku tematu")
    if DRY:
        print("[dry] dodalbym filtr tematu")
        return
    b = p.with_name(p.name + BAK)
    if not b.exists():
        shutil.copy2(p, b)
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    print("poprawiono: filtr tematu")
    py_compile.compile(p, doraise=True)
    print("mailbox.py: skladnia OK")


if __name__ == "__main__":
    main()
