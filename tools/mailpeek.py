# -*- coding: utf-8 -*-
import imaplib, json
from email import message_from_bytes
from email.header import decode_header
from pathlib import Path

acc = json.loads(Path("data/gmail_accounts.json").read_text("utf-8"))
acc.sort(key=lambda a: a.get("last_used", ""), reverse=True)
a = acc[0]
print("konto:", a["user"])

box = imaplib.IMAP4_SSL("imap.gmail.com")
box.login(a["user"], a["pass"])
box.select("INBOX")
typ, data = box.search(None, "ALL")
ids = data[0].split()[-10:]
for i in ids:
    typ, raw = box.fetch(i, "(RFC822)")
    m = message_from_bytes(raw[0][1])
    subj = "".join(p.decode(c or "utf-8", "ignore") if isinstance(p, bytes) else p
                   for p, c in decode_header(m.get("Subject", "")))
    print("-" * 40)
    print("data:", m.get("Date"))
    print("do:", m.get("To"))
    print("od:", m.get("From"))
    print("temat:", subj[:80])
box.logout()
