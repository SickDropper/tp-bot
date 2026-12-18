# -*- coding: utf-8 -*-
"""Klik 'Continue with email' z zakladki Log in (pierwszy widoczny).

python napraw_login_tab.py
"""
import py_compile
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
p = ROOT / "browser.py"
s = p.read_text(encoding="utf-8")

old = """                        await page.locator(sel).last.click(force=True,
                                                           timeout=4000)
                        print("   [form] continue with email (klik)")"""
new = """                        await page.locator(sel).first.click(force=True,
                                                            timeout=4000)
                        print("   [form] continue with email (klik)")"""

if new in s:
    print("juz poprawione")
    raise SystemExit(0)
if old not in s:
    raise SystemExit("nie znaleziono kliku continue")

b = p.with_name(p.name + ".przed-tab.bak")
if not b.exists():
    shutil.copy2(p, b)
p.write_text(s.replace(old, new, 1), encoding="utf-8")
py_compile.compile(p, doraise=True)
print("poprawiono: pierwszy widoczny przycisk (zakladka Log in)")
print("browser.py: skladnia OK")
