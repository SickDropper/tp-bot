# -*- coding: utf-8 -*-
"""Czyta wiersze arkusza logu. Bez argumentow ostatnie szesc, z zakresem konkretne."""
import sys

import gspread

import config

gc = gspread.service_account(filename=config.SA_KEY)
ws = gc.open_by_key(config.SHEET_LOG_ID).worksheet(config.LOG_TAB)
vals = ws.get_all_values()

if len(sys.argv) >= 3:
    a, b = int(sys.argv[1]), int(sys.argv[2])
else:
    ile = int(sys.argv[1]) if len(sys.argv) == 2 else 6
    a, b = max(1, len(vals) - ile + 1), len(vals)

print("wierszy:", len(vals))
for i in range(a, min(b, len(vals)) + 1):
    print(i, vals[i - 1])
