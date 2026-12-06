# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / "mailbox.py"
s = P.read_text(encoding="utf-8")

if "LIVE" in s and "mail_store" in s:
    raise SystemExit("mailbox.py: juz latany")


def sub(old, new, tag):
    global s
    if old not in s:
        raise SystemExit("BLOK: " + tag)
    s = s.replace(old, new, 1)


# dane skrzynki ladują w bazie i w pliku dla watch.py
sub('''                self.address, self._pwd = addr, pwd
                await self._tm_auth()
                return addr''',
    '''                self.address, self._pwd = addr, pwd
                await self._tm_auth()
                self._zapisz_live()
                return addr''',
    "tm creds")

sub('''        self.address = acc.get("email") or user
        self._host = _host_for(acc)
        self._cred = (user, pw)
        self._oauth = bool(acc.get("oauth"))
        _pool_mark(acc, "used_at")''',
    '''        self.address = acc.get("email") or user
        self._host = _host_for(acc)
        self._cred = (user, pw)
        self._oauth = bool(acc.get("oauth"))
        _pool_mark(acc, "used_at")
        db.save_mail_cred(self.address, "pool", password=pw,
                          oauth=1 if self._oauth else 0, host=self._host)''',
    "pool creds")

sub('''        self.address = _alias(user)
        self._host = "imap.gmail.com"
        self._cred = (user, pw)''',
    '''        self.address = _alias(user)
        self._host = "imap.gmail.com"
        self._cred = (user, pw)
        db.save_mail_cred(self.address, "gmail", password=pw, host=self._host)''',
    "gmail creds")

# skrzynka nie ginie po sukcesie
sub('''    async def close(self):
        try:
            if self.provider == "pool" and self.address and not self._got_code:
                _pool_mark({"email": self.address}, "failed_at")''',
    '''    def _zapisz_live(self):
        try:
            p = Path(config.LIVE_MAILBOXES)
            p.parent.mkdir(parents=True, exist_ok=True)
            try:
                rows = json.loads(p.read_text("utf-8"))
            except Exception:
                rows = []
            until = (datetime.now(timezone.utc)
                     + timedelta(days=config.MAIL_KEEPALIVE_DAYS)).isoformat()
            rows = [r for r in rows if r.get("address") != self.address]
            rows.append({"address": self.address, "password": self._pwd,
                         "provider": "mailtm", "until": until})
            _zapis(p, rows)
        except Exception:
            pass

    async def close(self):
        try:
            if self.provider == "pool" and self.address and not self._got_code:
                _pool_mark({"email": self.address}, "failed_at")
            elif self.provider == "pool" and self.address and self._got_code:
                release(self.address)''',
    "close")

sub("from datetime import date, datetime, timezone",
    "from datetime import date, datetime, timedelta, timezone", "import")

P.write_text(s, encoding="utf-8")
print("mailbox.py: dane skrzynki w bazie, live_mailboxes, release po sukcesie")
