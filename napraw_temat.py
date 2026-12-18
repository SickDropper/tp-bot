# -*- coding: utf-8 -*-
"""Akceptuje kazdy mail z kodem w temacie ('Use code NNNN', 'Log in with code NNNN').

python napraw_temat.py
"""
import py_compile
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
p = ROOT / "mailbox.py"
s = p.read_text(encoding="utf-8")

old = '''                    temat = parsed.get("Subject") or ""
                    if not any(k in temat.lower()
                               for k in ("log in", "zaloguj", "anmeld")):
                        continue
                    kod = ""
                    mt = re.search(r"(?:code|kod)\\D{0,10}(\\d{4})(?!\\d)",
                                   temat, re.I)
                    if mt:
                        kod = mt.group(1)
                    if not kod:
                        kod = _extract("\\n".join(czesci) + " " + temat)'''

new = '''                    temat = parsed.get("Subject") or ""
                    mt = re.search(r"(?:code|kod)\\D{0,12}(\\d{4})(?!\\d)",
                                   temat, re.I)
                    kod = ""
                    if mt:
                        kod = mt.group(1)
                    elif any(k in temat.lower()
                             for k in ("log in", "zaloguj", "anmeld")):
                        kod = _extract("\\n".join(czesci) + " " + temat)
                    else:
                        continue'''

if new in s:
    print("juz poprawione")
    raise SystemExit(0)
if old not in s:
    raise SystemExit("nie znaleziono bloku tematu")

b = p.with_name(p.name + ".przed-temat.bak")
if not b.exists():
    shutil.copy2(p, b)
p.write_text(s.replace(old, new, 1), encoding="utf-8")
py_compile.compile(p, doraise=True)
print("poprawiono: kod z tematu dowolnego maila")
print("mailbox.py: skladnia OK")
