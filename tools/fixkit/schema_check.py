# -*- coding: utf-8 -*-
"""Sprawdza, czy baza ma wszystko, czego wymaga kod."""
import sys

import db

WYMAGANE = {
    "verify_queue": ("id", "identity_id", "post_id", "mail", "url",
                     "created_at", "due_at", "tries", "state", "note"),
    "mail_store": ("email", "provider", "password", "oauth", "host",
                   "account_id", "until", "created_at", "dead_at"),
    "outbox": ("id", "payload", "rownum", "status", "tries", "created_at", "key"),
    "posts": ("id", "nr", "h", "stars", "url", "at", "check_at", "checked_at",
              "state", "confirmed_at"),
    "identities": ("id", "target_nr", "cc", "device_id", "seed", "canvas_seed",
                   "canvas_hash", "ip", "email", "email_domain", "viewport",
                   "ready_at", "state", "created_at", "warm_sessions",
                   "warm_last_at", "verify_state", "verify_at"),
    "seen": ("h", "sig", "open5", "nr", "at", "tri"),
    "targets_state": ("nr", "cap", "done_count", "posted_count", "hour_pref",
                      "last_done_at", "next_due_at", "week_start", "done_week",
                      "state", "first_seen"),
    "gb_usage": ("day", "mb"),
}

brak = 0
c = db.conn()
for tabela, kolumny in WYMAGANE.items():
    try:
        istnieja = {r["name"] for r in c.execute("PRAGMA table_info(%s)" % tabela)}
    except Exception as e:
        print("BRAK TABELI", tabela, e)
        brak += 1
        continue
    if not istnieja:
        print("BRAK TABELI", tabela)
        brak += 1
        continue
    for k in kolumny:
        if k not in istnieja:
            print("BRAK KOLUMNY", tabela + "." + k)
            brak += 1

if brak:
    print("\n", brak, "brakow - uruchom tools/fixkit/00_db.py i 01_db_flow.py")
    sys.exit(1)
print("schemat OK")
