# -*- coding: utf-8 -*-
from pathlib import Path

c = Path("config.py")
s = c.read_text(encoding="utf-8")
if "MAIL_FIXED_EMAIL" not in s:
    s = s.replace('MAILSLURP_KEY = os.getenv("MAILSLURP_KEY", "")',
                  'MAILSLURP_KEY = os.getenv("MAILSLURP_KEY", "")\n'
                  'MAIL_FIXED_EMAIL = os.getenv("MAIL_FIXED_EMAIL", "")')
    c.write_text(s, encoding="utf-8")

p = Path("mailbox.py")
src = p.read_text(encoding="utf-8")

src = src.replace(
    '    async def create(self, forbidden=()):\n        if self.provider == "mailslurp":',
    '    async def create(self, forbidden=()):\n'
    '        if self.provider == "manual":\n'
    '            self.address = config.MAIL_FIXED_EMAIL\n'
    '            return self.address\n'
    '        if self.provider == "mailslurp":')

src = src.replace(
    '    async def wait_code(self, timeout=180, interval=4.0):',
    '    async def wait_code(self, timeout=600, interval=4.0):\n'
    '        if self.provider == "manual":\n'
    '            return (await asyncio.to_thread(input, "kod z maila: ")).strip()')

p.write_text(src, encoding="utf-8")
print("tryb reczny gotowy")
