# -*- coding: utf-8 -*-
"""Cofa wpis kontrolny do stanu posted, zeby przetestowac rozwiazywanie URL."""
import db

URL = ("https://pl.trustpilot.com/submitted/review"
       "?correlationid=b72e5201-a663-4675-90f4-2e765866d3a0")

c = db.conn()
c.execute("UPDATE posts SET state='posted', url=? WHERE id=2", (URL,))
c.commit()
print(dict(c.execute("SELECT * FROM posts WHERE id=2").fetchone()))
