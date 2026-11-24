# -*- coding: utf-8 -*-
from pathlib import Path

p = Path("db.py")
s = p.read_text(encoding="utf-8")
s = s.replace(
    '        if r["email_domain"] == (ident["email"] or "").split("@")[-1]:\n'
    '            raise Stale("mail domain")',
    '        if r["email"] == (ident["email"] or ""):\n'
    '            raise Stale("mail")', 1)
p.write_text(s, encoding="utf-8")
print("bramka sprawdza pelny adres")
