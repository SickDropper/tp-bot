# -*- coding: utf-8 -*-
from pathlib import Path

p = Path("db.py")
s = p.read_text(encoding="utf-8")
s = s.replace('r["email_domain"] == (ident["email"] or "").split("@")[-1]',
              'r["email"] == (ident["email"] or "")', 1)
s = s.replace('raise Stale("mail domain")', 'raise Stale("mail")', 1)
p.write_text(s, encoding="utf-8")
print("assert_fresh poprawiony")
