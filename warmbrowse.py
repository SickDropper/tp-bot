# -*- coding: utf-8 -*-
"""Sesja przegladania Trustpilot na koncie w oknie oczekiwania."""
import random

import browser, db, identity

WEJSCIA = ("https://www.trustpilot.com/",
           "https://www.trustpilot.com/categories")


async def _pauza(page, lo=900, hi=2600):
    await page.wait_for_timeout(random.randint(lo, hi))


async def _przewin(page, n=3):
    for _ in range(n):
        try:
            await page.mouse.wheel(0, random.randint(350, 1100))
        except Exception:
            pass
        await _pauza(page)


async def browse(row, market, pool, target):
    ident = identity.restore(row, market)
    forbidden = {r["asn"] for r in db.last_identities(row["target_nr"], 5)}
    lease = await pool.acquire(ident["cc"], ident["id"], forbidden,
                               target.get("fallback_cc", ()))
    ident["ip"] = lease.ip
    ctx = None
    ok = False
    try:
        ctx = await browser.launch(ident, lease)
        page = ctx.pages[0]

        await page.goto(random.choice(WEJSCIA), wait_until="domcontentloaded",
                        timeout=60000)
        await browser.dismiss_consent(page)
        await _pauza(page, 1800, 4200)
        await _przewin(page, random.randint(2, 4))

        if random.random() < 0.5:
            try:
                await page.goto("https://www.trustpilot.com/categories",
                                wait_until="domcontentloaded", timeout=45000)
                await _pauza(page, 1500, 3500)
                await _przewin(page, 2)
            except Exception:
                pass

        profil = target.get("profile") or (
            "https://www.trustpilot.com/review/" + browser.bare(target["domain"]))
        await page.goto(profil, wait_until="domcontentloaded", timeout=60000)
        await _pauza(page, 2200, 5000)
        await _przewin(page, random.randint(2, 5))

        for _ in range(random.randint(1, 3)):
            try:
                karta = page.locator('article a[href*="/reviews/"]').first
                if await karta.count():
                    await karta.click(timeout=8000)
                    await _pauza(page, 2000, 4500)
                    await _przewin(page, 2)
                    await page.go_back(wait_until="domcontentloaded", timeout=45000)
                    await _pauza(page, 1200, 2600)
            except Exception:
                pass

        if random.random() < 0.6:
            try:
                przycisk = page.get_by_role("link", name=random.choice(
                    ["Write a review", "Napisz opinię", "Bewertung schreiben"]))
                if await przycisk.count():
                    await przycisk.first.click(timeout=8000)
                    await _pauza(page, 2500, 5000)
                    await _przewin(page, 2)
            except Exception:
                pass

        await _pauza(page, 1500, 4000)
        ok = True
    finally:
        if ctx:
            try:
                await ctx.close()
            except Exception:
                pass
        try:
            await pool.burn(lease)
        except Exception:
            pass
        if ok:
            db.warm_browsed(ident["id"])
