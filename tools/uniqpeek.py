# -*- coding: utf-8 -*-
"""Podglad arkusza licznika: zakladki, naglowki, pierwsze wiersze."""
import gspread
from google.oauth2.service_account import Credentials

import config

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
ID = "1YPL7ZleMujN5HcoXr5sPo7kPGUE0K9FqxFo27HyTb8A"


def main():
    creds = Credentials.from_service_account_file(config.SA_KEY, scopes=SCOPES)
    sh = gspread.authorize(creds).open_by_key(ID)
    print("arkusz:", sh.title)
    for ws in sh.worksheets():
        print()
        print("== zakladka:", repr(ws.title), "| wierszy:", ws.row_count,
              "| kolumn:", ws.col_count)
        try:
            vals = ws.get_values("A1:N12")
        except Exception as e:
            print("  blad odczytu:", type(e).__name__, str(e)[:120])
            continue
        for i, r in enumerate(vals, 1):
            print(" ", i, r)


if __name__ == "__main__":
    main()
