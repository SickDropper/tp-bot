# -*- coding: utf-8 -*-
from pathlib import Path

p = Path("mailbox.py")
s = p.read_text(encoding="utf-8")

s = s.replace(
    '        if self.provider in ("manual", "gmail"):\n'
    '            self.address = _alias(config.GMAIL_USER or config.MAIL_FIXED_EMAIL)\n'
    '            return self.address',
    '        if self.provider == "gmail":\n'
    '            await asyncio.to_thread(self._gmail_clear)\n'
    '            self.address = _alias(config.GMAIL_USER)\n'
    '            return self.address\n'
    '        if self.provider == "manual":\n'
    '            self.address = _alias(config.GMAIL_USER or config.MAIL_FIXED_EMAIL)\n'
    '            return self.address')

s = s.replace(
    "    def _gmail_fetch(self):",
    "    def _gmail_clear(self):\n"
    "        box = imaplib.IMAP4_SSL(\"imap.gmail.com\")\n"
    "        try:\n"
    "            box.login(config.GMAIL_USER, config.GMAIL_APP_PASS)\n"
    "            box.select(\"INBOX\")\n"
    "            typ, data = box.search(None, \"UNSEEN\", \"FROM\", \"trustpilot\")\n"
    "            ids = data[0].split()\n"
    "            if ids:\n"
    "                box.store(b\",\".join(ids), \"+FLAGS\", \"\\\\Seen\")\n"
    "        finally:\n"
    "            try:\n"
    "                box.logout()\n"
    "            except Exception:\n"
    "                pass\n\n"
    "    def _gmail_fetch(self):")

p.write_text(s, encoding="utf-8")
print("stare maile czyszczone")
