# -*- coding: utf-8 -*-
"""Uodparnia zapis puli maili na uszkodzenie pliku."""
from pathlib import Path

p = Path("mailbox.py")
t = p.read_text("utf-8")
zmian = 0

if "import os" not in t:
    t = t.replace("import asyncio, email, imaplib, json, random, re, secrets, string",
                  "import asyncio, email, imaplib, json, os, random, re, secrets, string, time", 1)
    zmian += 1

stare1 = '''def _read_json(path):
    txt = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    txt = re.sub(r",(\\s*[}\\]]\\s*)", r"\\1", txt)
    data = json.loads(txt)'''
nowe1 = '''def _zapis(path, dane):
    p = Path(path)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(dane, ensure_ascii=False, indent=2), "utf-8")
    os.replace(tmp, p)


def _read_json(path):
    txt = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    txt = re.sub(r",(\\s*[}\\]]\\s*)", r"\\1", txt)
    try:
        data = json.loads(txt)
    except json.JSONDecodeError:
        time.sleep(0.3)
        txt = Path(path).read_text(encoding="utf-8-sig", errors="replace")
        txt = re.sub(r",(\\s*[}\\]]\\s*)", r"\\1", txt)
        data = json.loads(txt)'''
if stare1 in t:
    t = t.replace(stare1, nowe1, 1)
    zmian += 1

stare2 = '''def _pool_mark(acc, pole):
    path = _pool_path()
    konta = json.loads(path.read_text("utf-8"))
    for a in konta:
        if a["email"] == acc["email"]:
            a[pole] = datetime.now(timezone.utc).isoformat()
    path.write_text(json.dumps(konta, ensure_ascii=False, indent=2), "utf-8")'''
nowe2 = '''def _pool_mark(acc, pole):
    path = _pool_path()
    for _ in range(3):
        konta = _read_json(path)
        for a in konta:
            if a.get("email") == acc.get("email"):
                a[pole] = datetime.now(timezone.utc).isoformat()
        try:
            _zapis(path, konta)
            return
        except Exception:
            time.sleep(0.2)'''
if stare2 in t:
    t = t.replace(stare2, nowe2, 1)
    zmian += 1

stare3 = '''    konta = json.loads(path.read_text("utf-8"))
    for a in konta:
        if a["email"].lower() == email.lower():'''
nowe3 = '''    konta = _read_json(path)
    for a in konta:
        if str(a.get("email", "")).lower() == email.lower():'''
if stare3 in t:
    t = t.replace(stare3, nowe3, 1)
    zmian += 1

if zmian < 4:
    raise SystemExit("podmieniono tylko %d z 4 fragmentow" % zmian)
p.write_text(t, "utf-8")
print("mailbox uodporniony")
