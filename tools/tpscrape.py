# -*- coding: utf-8 -*-
import asyncio, re
from datetime import datetime

import httpx
import gspread
from google.oauth2.service_account import Credentials

import config
from targets import load

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
RE_COUNT = [r'"reviewCount"\s*:\s*"?(\d[\d.,\s]*)"?', r'([\d\s.,]+)\s*recenzj']
RE_RATE = [r'"ratingValue"\s*:\s*"?([\d.,]+)"?', r'TrustScore:\s*([\d.,]+)\s*na']
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36")


def grab(html, pats):
    for p in pats:
        m = re.search(p, html)
        if m:
            v = m.group(1).replace(" ", "").replace("\u00a0", "").replace(",", ".")
            try:
                return float(v)
            except ValueError:
                pass
    return None


async def one(client, t, sem):
    url = t.get("profile") or t["evaluate"].replace("/evaluate/", "/review/")
    async with sem:
        for _ in range(3):
            try:
                r = await client.get(url, headers={"User-Agent": UA})
                if r.status_code == 200:
                    c = grab(r.text, RE_COUNT)
                    s = grab(r.text, RE_RATE)
                    if c is not None and s is not None:
                        return int(c), s
                await asyncio.sleep(2)
            except Exception:
                await asyncio.sleep(3)
    return None, None


async def main():
    creds = Credentials.from_service_account_file(config.SA_KEY, scopes=SCOPES)
    sh = gspread.authorize(creds).open_by_key(config.SHEET_LOG_ID)
    ws = sh.worksheet("Dane")
    targets = [t for t in await load() if t.get("profile")]
    sem = asyncio.Semaphore(4)
    async with httpx.AsyncClient(timeout=40, follow_redirects=True) as c:
        res = await asyncio.gather(*[one(c, t, sem) for t in targets])

    have = {r[0]: i + 3 for i, r in enumerate(ws.get("A3:A") or []) if r}
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    upd, add = [], []
    for t, (cnt, rate) in zip(targets, res):
        if cnt is None:
            continue
        row = [t["nr"], t["domain"], cnt, rate, ts]
        key = str(t["nr"])
        if key in have:
            upd.append({"range": f"A{have[key]}:E{have[key]}", "values": [row]})
        else:
            add.append(row)
        print(t["nr"], t["domain"], cnt, rate)
    if upd:
        ws.batch_update(upd, value_input_option="USER_ENTERED")
    if add:
        ws.append_rows(add, value_input_option="USER_ENTERED")
    print("zaktualizowane:", len(upd), "dodane:", len(add))


if __name__ == "__main__":
    asyncio.run(main())
