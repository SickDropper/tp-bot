# -*- coding: utf-8 -*-
"""Odtworzenie sciezki Mailbox na jednym koncie, z diagnostyka."""
import asyncio

import tools.xoauth as xoauth
from mailbox import Mailbox


async def main():
    m = Mailbox()
    m.provider = "pool"
    try:
        await m.create()
        print("adres:", m.address)
        print("oauth:", m._oauth, "| host:", m._host,
              "| dlugosc hasla:", len(m._cred[1] or "") if m._cred else "-")
        tok = await xoauth.token(m.address)
        print("token dlugosc:", len(tok or ""), "| prefix:", (tok or "")[:14])
        kod = await asyncio.to_thread(m._imap_fetch)
        print("fetch:", kod)
    finally:
        await m.close()


asyncio.run(main())
