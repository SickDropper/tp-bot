# -*- coding: utf-8 -*-
"""Test dostarczalnosci kodu Trustpilot na skrzynke z puli."""
import argparse
import asyncio
import email as email_mod
import json
import time
from pathlib import Path

import httpx

import config
import mailbox as mb

FOLDERS = ("INBOX", "Junk", "Junk Email")


def pick(email=None):
    konta = json.loads(Path(config.MAIL_POOL).read_text("utf-8"))
    if email:
        for a in konta:
            if a["email"].lower() == email.lower():
                return a
        raise SystemExit("nie ma takiego adresu w puli")
    wolne = [a for a in konta if not a.get("used_at")]
    if not wolne:
        raise SystemExit("pula pusta")
    return wolne[0]


def mark(acc):
    path = Path(config.MAIL_POOL)
    konta = json.loads(path.read_text("utf-8"))
    for a in konta:
        if a["email"] == acc["email"]:
            a["probe_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    path.write_text(json.dumps(konta, ensure_ascii=False, indent=2), "utf-8")


async def trigger(addr, proxy):
    from patchright.async_api import async_playwright
    serwer = None
    if proxy:
        u = httpx.URL(proxy)
        serwer = {"server": u.scheme + "://" + u.host + ":" + str(u.port)}
        if u.username:
            serwer["username"] = u.username
            serwer["password"] = u.password
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=False, proxy=serwer)
        ctx = await b.new_context(locale="pl-PL", timezone_id="Europe/Warsaw")
        page = await ctx.new_page()
        await page.goto("https://www.trustpilot.com/users/connect",
                        wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(2500)
        for sel in ('#onetrust-accept-btn-handler', 'button:has-text("Akceptuj")'):
            try:
                loc = page.locator(sel).first
                if await loc.is_visible(timeout=2000):
                    await loc.click()
                    await page.wait_for_timeout(800)
                    break
            except Exception:
                pass
        await page.click('button[name="reveal-email-flow"], '
                         'button:has-text("Continue with email")', timeout=20000)
        await page.wait_for_timeout(1500)
        await page.fill('input[type="email"], input[name="email"]', addr)
        await page.wait_for_timeout(600)
        await page.click('button[data-email-lookup-button="true"], '
                         'button[name="email-lookup"]', timeout=20000)
        await page.wait_for_timeout(2500)
        await b.close()


def scan(m):
    box = m._login()
    try:
        for folder in FOLDERS:
            typ, _ = box.select(folder)
            if typ != "OK":
                continue
            typ, data = box.search(None, "UNSEEN")
            if typ != "OK":
                continue
            for i in reversed(data[0].split()[-5:]):
                typ, msg = box.fetch(i, "(RFC822)")
                if typ != "OK":
                    continue
                parsed = email_mod.message_from_bytes(msg[0][1])
                czesci = []
                if parsed.is_multipart():
                    for part in parsed.walk():
                        if part.get_content_type() == "text/plain":
                            czesci.append((part.get_payload(decode=True) or b"")
                                          .decode("utf-8", "ignore"))
                else:
                    czesci.append((parsed.get_payload(decode=True) or b"")
                                  .decode("utf-8", "ignore"))
                kod = mb._extract("\n".join(czesci) + " "
                                  + (parsed.get("Subject") or ""))
                if kod:
                    return kod, folder
        return None, None
    finally:
        try:
            box.logout()
        except Exception:
            pass


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--email")
    ap.add_argument("--proxy", default="")
    ap.add_argument("--timeout", type=int, default=180)
    a = ap.parse_args()

    acc = pick(a.email)
    m = mb.Mailbox()
    m.provider = "pool"
    m.address = acc["email"]
    m._host = acc["host"]
    m._cred = (acc["email"], acc["pass"])
    m._oauth = bool(acc.get("oauth"))
    print("konto:", m.address)
    await asyncio.to_thread(m._imap_clear)

    print("otwieram strone rejestracji, podaje adres...")
    await trigger(m.address, a.proxy)
    print("czekam na maila, limit", a.timeout, "s")

    start = time.monotonic()
    while time.monotonic() - start < a.timeout:
        kod, folder = await asyncio.to_thread(scan, m)
        if kod:
            print("DOSZLO po", round(time.monotonic() - start), "s, folder:", folder)
            print("kod:", kod)
            mark(acc)
            return
        await asyncio.sleep(3)

    print("BRAK MAILA po", a.timeout, "s")
    mark(acc)


if __name__ == "__main__":
    asyncio.run(main())
