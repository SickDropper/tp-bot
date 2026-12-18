# -*- coding: utf-8 -*-
"""Dopisuje podglad URL i wyniku _wylogowany w prep.run_one.

python napraw_prep_url.py
"""
import py_compile
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
p = ROOT / "prep.py"
lines = p.read_text(encoding="utf-8").splitlines(keepends=True)

if any("url po evaluate" in l for l in lines):
    print("juz poprawione")
    raise SystemExit(0)

idx = None
for i, l in enumerate(lines):
    if (l.strip() == "await browser.open_evaluate(page, cel)"
            and l.startswith("        ")):
        idx = i
        break
if idx is None:
    raise SystemExit("brak open_evaluate na wcieciu 8")

b = p.with_name(p.name + ".przed-url.bak")
if not b.exists():
    shutil.copy2(b, p) if False else shutil.copy2(p, b)

lines.insert(idx + 1, '        print("   [prep] url po evaluate:", page.url)\n')
for i, l in enumerate(lines):
    if l.strip() == "if await _wylogowany(page):":
        lines.insert(i + 1,
                     '            print("   [prep] _wylogowany: True")\n')
        break
p.write_text("".join(lines), encoding="utf-8")
py_compile.compile(p, doraise=True)
print("prep.py: skladnia OK")
