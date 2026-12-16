# -*- coding: utf-8 -*-
"""Tokeny OAuth2 dla outlook.com. Wymienne i odswiezane w data/oauth.json."""
import asyncio
import json
import os
import sys
import time
from pathlib import Path

import httpx

CLIENT = "9e5f94bc-e8a4-4e73-b8be-63364c29d753"
SCOPE = "https://outlook.office.com/IMAP.AccessAsUser.All offline_access"
BASE = "https://login.microsoftonline.com/consumers/oauth2/v2.0"
STORE = Path("data/oauth.json")


def _load():
    try:
        t = STORE.read_text("utf-8")
        return json.loads(t) if t.strip() else {}
    except Exception:
        return {}


def _save(d):
    STORE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STORE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2), "utf-8")
    os.replace(tmp, STORE)


def _zapisz(email, d, client=CLIENT):
    baza = _load()
    baza[email.lower()] = {"refresh": d["refresh_token"], "client": client,
                           "access": d["access_token"],
                           "do": time.time() + d.get("expires_in", 3600) - 120}
    _save(baza)


async def token(email, proxy=None):
    """Zwraca wazny access token, odswiezajac go w razie potrzeby."""
    e = _load().get(email.lower())
    if not e:
        raise KeyError("brak tokena dla " + email)
    if e.get("access") and time.time() < e.get("do", 0):
        return e["access"]
    async with httpx.AsyncClient(timeout=httpx.Timeout(60.0), trust_env=False) as c:
        r = await c.post(BASE + "/token", data={
            "grant_type": "refresh_token",
            "client_id": e.get("client", CLIENT),
            "refresh_token": e["refresh"], "scope": SCOPE})
    d = r.json()
    if "access_token" not in d:
        raise RuntimeError("refresh: " + str(d.get("error", r.status_code)))
    _zapisz(email, d, e.get("client", CLIENT))
    return d["access_token"]


async def login(email, haslo, proxy=None):
    """Jednorazowy device login, gdy nie ma refresh tokena."""
    from patchright.async_api import async_playwright

    async with httpx.AsyncClient(timeout=30, trust_env=False) as c:
        r = await c.post(BASE + "/devicecode",
                         data={"client_id": CLIENT, "scope": SCOPE})
        r.raise_for_status()
        dc = r.json()

    print("kod:", dc["user_code"], "->", dc["verification_uri"])
    serwer = None
    if proxy:
        u = httpx.URL(proxy)
        serwer = {"server": u.scheme + "://" + u.host + ":" + str(u.port)}
        if u.username:
            serwer["username"] = u.username
            serwer["password"] = u.password

    async with async_playwright() as p:
        b = await p.chromium.launch(headless=False, proxy=serwer)
        page = await b.new_page()
        await page.goto(dc["verification_uri"], wait_until="domcontentloaded")
        await page.fill('input[type="email"], input[name="loginfmt"]', email)
        await page.click('input[type="submit"], button[type="submit"]')
        await page.wait_for_timeout(2500)
        await page.fill('input[type="password"], input[name="passwd"]', haslo)
        await page.click('input[type="submit"], button[type="submit"]')
        await page.wait_for_timeout(4000)
        for sel in ('input[type="submit"]', 'button:has-text("No")',
                    'button:has-text("Tak")', 'button:has-text("Yes")',
                    'button:has-text("Accept")', 'button:has-text("Akceptuj")'):
            try:
                loc = page.locator(sel).first
                if await loc.is_visible(timeout=1500):
                    await loc.click()
                    await page.wait_for_timeout(2500)
            except Exception:
                pass
        await page.wait_for_timeout(3000)
        await b.close()

    async with httpx.AsyncClient(timeout=30, trust_env=False) as c:
        for _ in range(60):
            r = await c.post(BASE + "/token", data={
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                "client_id": CLIENT, "device_code": dc["device_code"]})
            d = r.json()
            if "access_token" in d:
                _zapisz(email, d)
                return d
            if d.get("error") not in ("authorization_pending", "slow_down"):
                raise RuntimeError(d.get("error_description") or d.get("error"))
            await asyncio.sleep(d.get("interval", 5))
    raise RuntimeError("token nie przyszedl")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit("python -m tools.xoauth email haslo")
    print(asyncio.run(login(sys.argv[1], sys.argv[2])))
