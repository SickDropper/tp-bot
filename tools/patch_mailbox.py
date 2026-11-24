# -*- coding: utf-8 -*-
from pathlib import Path

p = Path("mailbox.py")
src = p.read_text(encoding="utf-8")

src = src.replace(
    '    async def create(self):\n        if self.provider == "mailslurp":\n'
    '            return await self._ms_create()\n        return await self._tm_create()',
    '    async def create(self, forbidden=()):\n        if self.provider == "mailslurp":\n'
    '            return await self._ms_create()\n        return await self._tm_create(forbidden=forbidden)')

src = src.replace('    async def _tm_create(self, attempts=6):',
                  '    async def _tm_create(self, attempts=6, forbidden=()):')

src = src.replace(
    '            domains = [d["domain"] for d in r.json()["hydra:member"]]',
    '            domains = [d["domain"] for d in r.json()["hydra:member"]]\n'
    '            domains = [d for d in domains if d not in forbidden] or domains')

p.write_text(src, encoding="utf-8")
print("create przyjmuje forbidden")
