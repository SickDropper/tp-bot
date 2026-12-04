# -*- coding: utf-8 -*-
"""Cofa wpis kontrolny do stanu posted i terminu w przeszlosci."""
from datetime import datetime, timedelta, timezone

import db

URL = ("https://pl.trustpilot.com/submitted/review"
       "?correlationid=b72e5201-a663-4675-90f4-2e765866d3a0")

c = db.conn()
c.execute("UPDATE posts SET state='posted', url=?, check_at=? WHERE id=2",
          (URL, (datetime.now(timezone.utc) - timedelta(minutes=1))
           .isoformat(timespec="seconds")))
c.commit()
print(dict(c.execute("SELECT * FROM posts WHERE id=2").fetchone()))
