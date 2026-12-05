# -*- coding: utf-8 -*-
"""Uzupelnia brakujace linki w arkuszu. Wypisuje kazdy etap dopasowania."""
import json

import gspread

import config
import db

gc = gspread.service_account(filename=config.SA_KEY)
ws = gc.open_by_key(config.SHEET_LOG_ID).worksheet(config.LOG_TAB)
vals = ws.get_all_values()
print("wierszy w arkuszu:", len(vals))

dane = {}
for r in db.conn().execute("SELECT id, payload FROM outbox"):
    try:
        pid = json.loads(r["payload"]).get("post_id")
    except Exception:
        continue
    if pid:
        dane[pid] = json.loads(r["payload"])
print("payloadow z post_id:", len(dane))

posty = db.conn().execute("SELECT * FROM posts WHERE url IS NOT NULL AND url<>''").fetchall()
print("postow z linkiem:", len(posty))

poprawione = 0
for p in posty:
    surowy = dane.get(p["id"])
    print("post", p["id"], "| nr", p["nr"], "| payload:", "jest" if surowy else "BRAK")
    if not surowy:
        continue
    email = str(surowy.get("email", "")).strip().lower()
    tekst = str(surowy.get("text", ""))[:40]
    nr = str(surowy.get("nr", ""))
    trafienia = []
    for i, row in enumerate(vals, start=1):
        if len(row) < 6:
            continue
        ten_sam_mail = str(row[3]).strip().lower() == email
        ten_sam_tekst = str(row[5])[:40] == tekst
        ten_sam_nr = len(row) > 12 and str(row[12]).strip() == nr
        ma_link = len(row) > 10 and row[10].strip()
        if ten_sam_mail and (ten_sam_tekst or ten_sam_nr) and not ma_link:
            trafienia.append(i)
    print("   trafien:", trafienia[:5])
    if not trafienia:
        continue
    i = trafienia[0]
    ws.update("J" + str(i) + ":K" + str(i), [["done", p["url"]]],
              value_input_option="RAW")
    print("   uzupelniono wiersz", i)
    poprawione += 1

print("uzupelnione:", poprawione)
