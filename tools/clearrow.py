# -*- coding: utf-8 -*-
"""Czysci podany wiersz arkusza logu."""
import sys

import gspread

import config

row = int(sys.argv[1])
gc = gspread.service_account(filename=config.SA_KEY)
ws = gc.open_by_key(config.SHEET_LOG_ID).worksheet(config.LOG_TAB)
ws.batch_clear(["A" + str(row) + ":N" + str(row)])
print("wyczyszczono wiersz", row)
