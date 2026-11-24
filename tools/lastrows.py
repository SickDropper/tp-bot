# -*- coding: utf-8 -*-
import json, sqlite3

c = sqlite3.connect("data/bot.db")
for r in c.execute("SELECT id,status,payload FROM outbox ORDER BY id DESC LIMIT 12"):
    p = json.loads(r[2])
    print(r[0], r[1], p.get("data"), "nr", p.get("nr"), p.get("email"))
    print("   ", p.get("error", "")[:240])
