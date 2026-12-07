# -*- coding: utf-8 -*-
"""Licznik 'Opinie Unikalne' w arkuszu podsumowania."""
import gspread
from google.oauth2.service_account import Credentials

import config

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


def _norm(u):
    d = (u or "").strip().lower()
    if "//" in d:
        d = d.split("//", 1)[1]
    d = d.split("/", 1)[0]
    return d[4:] if d.startswith("www.") else d


def _ws():
    creds = Credentials.from_service_account_file(config.SA_KEY, scopes=SCOPES)
    return gspread.authorize(creds).open_by_key(config.UNIQUE_SHEET_ID) \
        .worksheet(config.UNIQUE_TAB)


def deleted_count():
    import db
    return db.conn().execute(
        "SELECT COUNT(*) FROM posts WHERE state='deleted'").fetchone()[0]


def set_deleted(wartosc):
    _ws().update_cell(config.UNIQUE_DELETED_ROW,
                      config.UNIQUE_DELETED_COL, int(wartosc))
    return wartosc


def bump(domain, delta=1):
    """Zmienia licznik domeny o delta. Zwraca nowa wartosc albo None."""
    want = _norm(domain)
    if not want:
        return None
    ws = _ws()
    domeny = ws.col_values(config.UNIQUE_DOMAIN_COL)
    for i, v in enumerate(domeny[config.UNIQUE_FIRST_ROW - 1:],
                          start=config.UNIQUE_FIRST_ROW):
        if _norm(v) != want:
            continue
        stare = ws.cell(i, config.UNIQUE_COUNT_COL).value
        try:
            n = int(str(stare).strip() or 0)
        except ValueError:
            n = 0
        n = max(n + delta, 0)
        ws.update_cell(i, config.UNIQUE_COUNT_COL, n)
        return n
    return None
