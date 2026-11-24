# -*- coding: utf-8 -*-
from pathlib import Path

p = Path("mailbox.py")
s = p.read_text(encoding="utf-8")

s = s.replace(
    '        self.inbox_id = None\n        self._seen = set()',
    '        self.inbox_id = None\n        self._seen = set()\n        self._cred = None', 1)

s = s.replace(
    '''        if self.provider == "gmail":
            await asyncio.to_thread(self._gmail_clear)
            self.address = _alias(config.GMAIL_USER)
            return self.address''',
    '''        if self.provider == "gmail":
            user, pwd = self._pick_account()
            self._cred = (user, pwd)
            await asyncio.to_thread(self._gmail_clear)
            self.address = user
            return self.address''', 1)

s = s.replace(
    "    def _gmail_clear(self):",
    '''    def _pick_account(self):
        import datetime, json, random
        from pathlib import Path

        f = Path("data/gmail_accounts.json")
        data = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
        if not data:
            raise RuntimeError("brak kont w data/gmail_accounts.json")
        today = datetime.date.today()
        ready = [a for a in data
                 if not a.get("last_used")
                 or (today - datetime.date.fromisoformat(a["last_used"])).days >= 3]
        if ready:
            acc = random.choice(ready)
        else:
            acc = sorted(data, key=lambda a: a.get("last_used") or "0")[0]
        acc["last_used"] = today.isoformat()
        f.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return acc["user"], acc["pass"]

    def _gmail_clear(self):''', 1)

s = s.replace('box.login(config.GMAIL_USER, config.GMAIL_APP_PASS)',
              'box.login(self._cred[0], self._cred[1])')
p.write_text(s, encoding="utf-8")
print("pula kont podlaczona")
