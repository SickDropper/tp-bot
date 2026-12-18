# -*- coding: utf-8 -*-
"""Usuwa podglad [dbg] z mailbox.py."""
import py_compile
import shutil
from pathlib import Path

p = Path(__file__).resolve().parent / "mailbox.py"
s = p.read_text(encoding="utf-8")
blok = '''                    print("   [dbg]", folder, "| temat:",
                          (parsed.get("Subject") or "")[:45],
                          "| trafiony:", ja in odbiorcy or baza in odbiorcy,
                          "| odb:", odbiorcy[:70])
'''
if blok not in s:
    print("juz usuniete")
    raise SystemExit(0)
b = p.with_name(p.name + ".przed-nodbg.bak")
if not b.exists():
    shutil.copy2(p, b)
p.write_text(s.replace(blok, "", 1), encoding="utf-8")
py_compile.compile(p, doraise=True)
print("usunieto [dbg], mailbox.py: skladnia OK")
