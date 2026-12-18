# -*- coding: utf-8 -*-
"""Smierc sterownika nie karze konta - reset i ponowienie bez opoznienia.

python napraw_driver.py
"""
import py_compile
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
p = ROOT / "prep.py"
lines = p.read_text(encoding="utf-8").splitlines(keepends=True)

if any("sterownik padl" in l for l in lines):
    print("juz poprawione")
    raise SystemExit(0)

idx = None
for i, l in enumerate(lines):
    if l.strip() == "except Exception as e:":
        idx = i
        break
if idx is None:
    raise SystemExit("brak ogolnego except")

b = p.with_name(p.name + ".przed-driver.bak")
if not b.exists():
    shutil.copy2(p, b)

WSTAW = [
    '        tekst = str(e)\n',
    '        if ("Connection closed" in tekst or "Target closed" in tekst\n',
    '                or "driver" in tekst.lower()):\n',
    '            browser.reset_driver()\n',
    '            db.conn().execute("UPDATE identities SET ready_at=? WHERE id=?",\n',
    '                              (db.now(), ident["id"]))\n',
    '            db.conn().commit()\n',
    '            print("   [prep] sterownik padl, konto bez kary")\n',
    '            raise\n',
]
lines[idx + 1:idx + 1] = WSTAW
p.write_text("".join(lines), encoding="utf-8")
py_compile.compile(p, doraise=True)
print("wstawiono obsluge smierci sterownika")
print("prep.py: skladnia OK")
