# -*- coding: utf-8 -*-
"""Loguje URL po kliku 'Continue with email'.

python napraw_login2.py
"""
import py_compile
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
p = ROOT / "browser.py"
old = '''                        print("   [form] continue with email (klik)")'''
new = '''                        print("   [form] continue with email (klik)")
                        print("   [form] url po kliku:", page.url)'''
s = p.read_text(encoding="utf-8")
if new in s:
    print("juz poprawione")
else:
    b = p.with_name(p.name + ".przed-login2.bak")
    if not b.exists():
        shutil.copy2(p, b)
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    print("poprawiono: log url")
    py_compile.compile(p, doraise=True)
    print("browser.py: skladnia OK")
