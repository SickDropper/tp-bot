# -*- coding: utf-8 -*-
"""Diagnostyka pobrania strony opinii."""
import asyncio

import httpx

URL = "https://pl.trustpilot.com/reviews/6b112531c8ac22c2ba66eeef"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
      " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


async def proba(naglowki):
    try:
        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as c:
            r = await c.get(URL, headers=naglowki)
        print("HTTP", r.status_code, "| dlugosc:", len(r.text),
              "| server:", r.headers.get("server"))
        print("  poczatek:", r.text[:160].replace("\n", " "))
    except Exception as e:
        print("EXC", type(e).__name__, str(e)[:180])


async def main():
    print("-- sam UA --")
    await proba({"User-Agent": UA})
    print("-- UA + naglowki przegladarki --")
    await proba({"User-Agent": UA,
                 "Accept": "text/html,application/xhtml+xml",
                 "Accept-Language": "pl-PL,pl;q=0.9,en;q=0.7"})


asyncio.run(main())
