# -*- coding: utf-8 -*-
import sqlite3

c = sqlite3.connect("data/bot.db")
c.execute("DELETE FROM outbox WHERE status='failed'")
c.commit()
print("wyczyszczone")
