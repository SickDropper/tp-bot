# -*- coding: utf-8 -*-
"""Podglad pracy _imap_fetch: folder, temat, odbiorcy, kod.

python napraw_dbg.py
"""
import py_compile
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
p = ROOT / "mailbox.py"
s = p.read_text(encoding="utf-8")

if "[dbg]" in s:
    print("juz poprawione")
    raise SystemExit(0)

old = '''                    odbiorcy = " ".join(str(parsed.get(h) or "") for h in
                                        ("Delivered-To", "X-Original-To",
                                         "To", "Cc")).lower()'''
new = '''                    odbiorcy = " ".join(str(parsed.get(h) or "") for h in
                                        ("Delivered-To", "X-Original-To",
                                         "To", "Cc")).lower()
                    print("   [dbg]", folder, "| temat:",
                          (parsed.get("Subject") or "")[:45],
                          "| trafiony:", ja in odbiorcy or baza in odbiorcy,
                          "| odb:", odbiorcy[:70])'''
if old not in s:
    raise SystemExit("nie znaleziono budowy odbiorcow")

b = p.with_name(p.name + ".przed-dbg.bak")
if not b.exists():
    shutil.copy2(p, b)
p.write_text(s.replace(old, new, 1), encoding="utf-8")
py_compile.compile(p, doraise=True)
print("dodano podglad, mailbox.py: skladnia OK")
