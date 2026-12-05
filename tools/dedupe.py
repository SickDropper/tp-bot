# -*- coding: utf-8 -*-
"""Usuwa z arkusza wiersze pending, ktore powtarzaja nastepny wiersz."""
import gspread

import config

gc = gspread.service_account(filename=config.SA_KEY)
ws = gc.open_by_key(config.SHEET_LOG_ID).worksheet(config.LOG_TAB)
vals = ws.get_all_values()

do_usuniecia = []
for i in range(len(vals) - 1):
    a, b = vals[i], vals[i + 1]
    if len(a) < 11 or len(b) < 11:
        continue
    if a[9] == "pending" and b[9] == "done" and a[3] == b[3] and a[5] == b[5]:
        do_usuniecia.append(i + 1)

for row in reversed(do_usuniecia):
    ws.batch_clear(["A" + str(row) + ":N" + str(row)])
    print("wyczyszczono", row)
print("usunieto:", len(do_usuniecia))
