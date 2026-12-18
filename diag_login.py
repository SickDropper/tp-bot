# -*- coding: utf-8 -*-
"""Co realnie pokazuje Trustpilot po wejsciu na connect i evaluate.

python diag_login.py amyyHaydonf74+wkxbat05@gmail.com
"""
import asyncio
import sys

import browser, config, db, identity
from ip_pool import Pool
from providers import Provider
from targets import load

SEL = ("#signup-email-input", "#email-lookup", "#verification-code-input",
       "textarea")


async def main(email):
    row = db.conn().execute("SELECT * FROM identities WHERE email=?",
                            (email,)).fetchone()
    if not row:
        raise SystemExit("brak konta " + email)
    targets = await load()
    t = next((x for x in targets if x["nr"] == row["target_nr"]), None)
    if not t:
        raise SystemExit("brak targetu " + str(row["target_nr"]))
    ident = identity.restore(row, t["market"])
    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))
    lease = await pool.acquire(ident["cc"], ident["id"], set(), ())
    ident["ip"] = lease.ip
    ctx = None
    try:
        ctx = await browser.launch(ident, lease)
        page = ctx.pages[0]

        print("\n== connect")
        await page.goto("https://www.trustpilot.com/users/connect?locale="
                        + ident["locale"], wait_until="domcontentloaded",
                        timeout=60000)
        await page.wait_for_timeout(4000)
        await browser.dismiss_consent(page)
        print("URL:", page.url)
        for sel in SEL:
            print("   ", sel, "->", await page.locator(sel).count())
        await browser._formularz_email(page, ident)
        print("po _formularz_email:")
        for sel in SEL:
            print("   ", sel, "->", await page.locator(sel).count())
        await browser._snap(page, "diag-connect")

        print("\n== evaluate")
        await browser.open_evaluate(page, t)
        print("URL:", page.url)
        for sel in SEL:
            print("   ", sel, "->", await page.locator(sel).count())
        await browser._snap(page, "diag-evaluate")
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
        await browser.shutdown()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
