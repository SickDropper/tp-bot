# -*- coding: utf-8 -*-
import os
import shutil
import time

import config, db

c = db.conn()
rows = c.execute(
    "SELECT id FROM identities WHERE state='used' AND id NOT IN"
    " (SELECT identity_id FROM verify_queue WHERE state='wait')").fetchall()
usuniete = 0
for r in rows:
    p = os.path.join(config.PROFILE_DIR, r["id"])
    if os.path.isdir(p):
        shutil.rmtree(p, ignore_errors=True)
        usuniete += 1

d = config.DEBUG_DIR
if os.path.isdir(d):
    for f in os.listdir(d):
        fp = os.path.join(d, f)
        try:
            if time.time() - os.path.getmtime(fp) > 86400:
                os.remove(fp)
        except Exception:
            pass

print("usuniete profile:", usuniete)
