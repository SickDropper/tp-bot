# -*- coding: utf-8 -*-
"""Podglad i test skrzynki konta. Nic nie zmienia.

python -m tools.skrzynkatest --one adres@outlook.com
python -m tools.skrzynkatest --peek --one adres@gmail.com
python -m tools.skrzynkatest --warm 5
"""
import argparse
import asyncio
import email

import db, prep
import tools.xoauth as xoauth


async def _test(adres, peek=False):
    row = db.pick_mail_cred(adres)
    if not row:
        print(adres, "-> BRAK wpisu w mail_store (albo dead_at)")
        return
    print(adres, "| provider", row["provider"], "| host", row["host"],
          "| oauth", row["oauth"], "| user", row["user"],
          "| haslo", "jest" if row["password"] else "BRAK")
    box = prep.skrzynka(adres)
    try:
        await asyncio.to_thread(box._imap_check)
        print("  LOGOWANIE: OK")
    except Exception as e:
        print("  LOGOWANIE: PADLO", type(e).__name__, str(e)[:160])
        await box.close()
        return
    if peek:
        await asyncio.to_thread(_peek, box)
    try:
        print("  KOD z UNSEEN:", await asyncio.to_thread(box._imap_fetch))
    except Exception as e:
        print("  FETCH: PADLO", type(e).__name__, str(e)[:160])
    await box.close()


def _peek(box):
    m = box._login()
    try:
        for folder in box._foldery(m):
            try:
                typ, _ = m.select(folder)
            except Exception:
                continue
            if typ != "OK":
                continue
            typ, dane = m.search(None, "ALL")
            if typ != "OK" or not dane or not dane[0]:
                continue
            ids = dane[0].split()[-8:]
            print("  -- folder", folder, "| wiadomosci:", len(dane[0].split()))
            for i in reversed(ids):
                typ, msg = m.fetch(
                    i, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE TO)])")
                if typ != "OK":
                    continue
                h = email.message_from_bytes(msg[0][1])
                print("    ", (h.get("Date") or "?")[:31],
                      "|", (h.get("From") or "?")[:45],
                      "|", (h.get("To") or "?")[:40],
                      "|", (h.get("Subject") or "?")[:45])
    finally:
        try:
            m.logout()
        except Exception:
            pass


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--one")
    ap.add_argument("--warm", type=int, default=0)
    ap.add_argument("--peek", action="store_true")
    a = ap.parse_args()
    if a.one:
        return await _test(a.one, a.peek)
    if not a.warm:
        raise SystemExit("podaj --one albo --warm N")
    rows = db.conn().execute(
        "SELECT email FROM identities WHERE state IN ('warm','prepped')"
        " ORDER BY created_at DESC LIMIT ?", (a.warm,)).fetchall()
    for r in rows:
        await _test(r["email"], a.peek)


if __name__ == "__main__":
    asyncio.run(main())
