import argparse
import asyncio
import json

import httpx
from patchright.async_api import async_playwright

import devices
import fp_inject

ap = argparse.ArgumentParser()
ap.add_argument("--url", default="https://www.trustpilot.com")
ap.add_argument("--proxy", default="")
a = ap.parse_args()

ident = {"device": devices.DEVICES[0], "ua": "test", "tz": "Europe/Warsaw",
         "locale": "pl-PL", "canvas_seed": 1, "audio_seed": 2}
script = fp_inject.INIT % {"device": json.dumps(ident["device"]),
                           "canvas_seed": 1, "audio_seed": 2}
script += "\nwindow.__fp2 = 'cdp';\n"
print("dlugosc skryptu:", len(script))


def serwer(url):
    if not url:
        return None
    u = httpx.URL(url)
    d = {"server": u.scheme + "://" + u.host + ":" + str(u.port)}
    if u.username:
        d["username"] = u.username
        d["password"] = u.password
    return d


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=False, proxy=serwer(a.proxy))
        ctx = await b.new_context()
        page = await ctx.new_page()
        cdp = await ctx.new_cdp_session(page)
        await cdp.send("Page.enable")
        identyfikator = await cdp.send("Page.addScriptToEvaluateOnNewDocument",
                                       {"source": script})
        print("zarejestrowany:", identyfikator)
        await page.goto(a.url, wait_until="domcontentloaded", timeout=60000)
        print("url:", page.url)
        print("platform:", await page.evaluate("() => navigator.platform"))
        print("cores:", await page.evaluate("() => navigator.hardwareConcurrency"))
        print("ua:", (await page.evaluate("() => navigator.userAgent"))[:60])
        print("fp:", await page.evaluate("() => window.__fp"))
        print("fp2:", await page.evaluate("() => window.__fp2"))
        print("webdriver:", await page.evaluate("() => navigator.webdriver"))
        await b.close()


asyncio.run(main())
