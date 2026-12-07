# -*- coding: utf-8 -*-
import asyncio
import email
import imaplib
import re
import sys

import db
import mailbox as mb
import tools.xoauth as xoauth

ADRES = sys.argv[1] if len(sys.argv) > 1 else ""


def login(acc):
    tok = asyncio.run(xoauth.token(acc["email"]))
    host = acc.get("host") or mb._host_for(acc)
    box = imaplib.IMAP4_SSL(host, 993, timeout=25)
    box.authenticate("XOAUTH2", lambda _: (
        "user=" + acc["email"] + "\x01auth=Bearer " + tok + "\x01\x01").encode())
    return box


def main():
    acc = db.pick_mail_cred(ADRES)
    if not acc:
        raise SystemExit("brak konta w mail_store: " + ADRES)
    acc = dict(acc)
    box = login(acc)
    try:
        typ, dane = box.list()
        print("foldery:")
        for l in dane or []:
            print("  ", l.decode("utf-8", "replace"))
        for folder in ("INBOX", '"Junk Email"', '"Junk"'):
            typ, _ = box.select(folder)
            print("\n==", folder, "select:", typ)
            if typ != "OK":
                continue
            typ, dane = box.search(None, '(FROM "trustpilot")')
            print("  search FROM trustpilot:", typ,
                  dane[0][:120] if dane and dane[0] else b"")
            typ, dane = box.search(None, "ALL")
            if typ != "OK" or not dane[0]:
                print("  ALL: brak")
                continue
            ids = dane[0].split()[-10:]
            print("  wiadomosci:", len(dane[0].split()), "| ostatnie:", len(ids))
            for i in reversed(ids):
                typ, msg = box.fetch(i, "(RFC822)")
                if typ != "OK":
                    continue
                m = email.message_from_bytes(msg[0][1])
                print("  ---")
                print("  od:", m.get("From"))
                print("  temat:", m.get("Subject"))
                print("  data:", m.get("Date"))
                tekst = ""
                if m.is_multipart():
                    for p in m.walk():
                        if p.get_content_type() in ("text/plain", "text/html"):
                            tekst += (p.get_payload(decode=True) or b""
                                      ).decode("utf-8", "ignore")
                else:
                    tekst = (m.get_payload(decode=True) or b"").decode("utf-8", "ignore")
                for l in re.findall(r"https?://[^\s\"'<>]{15,200}", tekst)[:8]:
                    print("  link:", l[:160])
    finally:
        try:
            box.logout()
        except Exception:
            pass


main()
