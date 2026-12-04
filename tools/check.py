# -*- coding: utf-8 -*-
"""Kontrola zycia opinii. Zniknieta po 7 dniach -> -1 w liczniku."""
import argparse
import asyncio
import json
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import unquote, urlsplit

from patchright.async_api import async_playwright

import config, db, outbox, unique_log
from providers import Provider

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
      " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

ARGS = ["--disable-blink-features=AutomationControlled",
        "--disable-quic", "--dns-prefetch-disable"]


def _now():
    return datetime.now(timezone.utc)


def _wiek(post):
    try:
        return (_now() - datetime.fromisoformat(post["at"])).total_seconds()
    except Exception:
        return 0


def _proxy():
    if not (config.PROXY_USER and config.PROXY_PASS):
        return None
    p = Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS)
    u = p.build_url("pl", "chk" + secrets.token_hex(4))
    s = urlsplit(u)
    return {"server": "http://%s:%s" % (s.hostname, s.port),
            "username": unquote(s.username or ""),
            "password": unquote(s.password or "")}


def _outbox_row(post_id):
    rows = db.conn().execute(
        "SELECT id, payload FROM outbox WHERE payload LIKE ?",
        ('%"post_id": ' + str(post_id) + '%',)).fetchall()
    for r in rows:
        try:
            if json.loads(r["payload"]).get("post_id") == post_id:
                return r
        except Exception:
            continue
    return None


def _pole(post_id, klucze):
    row = _outbox_row(post_id)
    if not row:
        return ""
    try:
        p = json.loads(row["payload"])
    except Exception:
        return ""
    for k in klucze:
        v = p.get(k)
        if v:
            return v
    return ""


def _oznacz(post_id, status, opis=""):
    row = _outbox_row(post_id)
    if row:
        outbox.finish(row["id"], status, opis)


def _profil(domena):
    d = (domena or "").lower()
    if "//" in d:
        d = d.split("//", 1)[1]
    d = d.split("/", 1)[0]
    if d.startswith("www."):
        d = d[4:]
    return "https://pl.trustpilot.com/review/" + d


async def _stan(page):
    tytul = (await page.title()).lower()
    try:
        tresc = (await page.evaluate(
            "() => document.body ? document.body.innerText.slice(0, 4000) : ''")).lower()
    except Exception:
        tresc = ""
    return tytul, tresc


async def _czekaj(page, kod):
    tytul, tresc = await _stan(page)
    for _ in range(8):
        if kod != 403 and "verifying connection" not in tytul:
            break
        await page.wait_for_timeout(2500)
        tytul, tresc = await _stan(page)
        if "trustpilot" in tresc:
            kod = 200
    return kod, tytul, tresc


async def _rozwiąż(page, post):
    domena = _pole(post["id"], ("strona", "domena"))
    tekst = " ".join(_pole(post["id"], ("text", "tresc")).lower().split())[:60]
    nazwa = " ".join(_pole(post["id"], ("name", "imie")).lower().split())
    if not domena or not (tekst or nazwa):
        print("   [url] brak danych:", repr(domena), repr(tekst), repr(nazwa))
        return ""
    zaczep = tekst or nazwa

    for nr in (1, 2, 3):
        cel = _profil(domena) + ("?page=" + str(nr) if nr > 1 else "")
        try:
            odp = await page.goto(cel, wait_until="domcontentloaded", timeout=45000)
        except Exception as e:
            print("   [url] goto:", type(e).__name__, str(e)[:120])
            continue
        await page.wait_for_timeout(2200)
        kod, tytul, tresc = await _czekaj(page, odp.status if odp else 0)
        try:
            ile = await page.locator('a[href*="/reviews/"]').count()
        except Exception:
            ile = -1
        print("   [url] strona", nr, "| kod:", kod, "| linkow:", ile,
              "| zaczep w tresci:", zaczep in tresc)

        link = ""
        for _ in range(4):
            try:
                link = await page.evaluate("""(n) => {
                    const a = [...document.querySelectorAll('a[href*="/reviews/"]')];
                    for (const el of a) {
                        const karta = el.closest('article') || el.parentElement;
                        if (karta && karta.innerText.toLowerCase().includes(n))
                            return el.href;
                    }
                    return "";
                }""", zaczep)
            except Exception:
                link = ""
            if link:
                break
            await page.mouse.wheel(0, 2000)
            await page.wait_for_timeout(1600)

        if link:
            db.conn().execute("UPDATE posts SET url=? WHERE id=?", (link, post["id"]))
            db.conn().commit()
            print("   [url] rozwiazano ->", link)
            return link

    return ""


async def one(page, post):
    url = post["url"] or ""
    if not url:
        db.set_check_state(post["id"], "gone")
        return "brak url"

    if "/submitted/" in url:
        url = await _rozwiąż(page, post)
        if not url:
            nxt = (_now() + timedelta(hours=6)).isoformat(timespec="seconds")
            db.conn().execute("UPDATE posts SET check_at=? WHERE id=?",
                              (nxt, post["id"]))
            db.conn().commit()
            return "nie rozwiazano url"

    try:
        odp = await page.goto(url, wait_until="domcontentloaded", timeout=45000)
    except Exception as e:
        print("   exc:", type(e).__name__, str(e)[:120])
        return "retry"
    await page.wait_for_timeout(2500)

    kod = odp.status if odp else 0
    kod, tytul, tresc = await _czekaj(page, kod)

    if kod == 403 or "verifying connection" in tytul:
        return "retry 403"

    if kod in (404, 410) or "page not found" in tytul or "nie znaleziono" in tresc:
        if _wiek(post) < config.POST_TTL_DAYS * 86400:
            nxt = (_now() + timedelta(days=1)).isoformat(timespec="seconds")
            db.conn().execute("UPDATE posts SET check_at=? WHERE id=?",
                              (nxt, post["id"]))
            db.conn().commit()
            return "zniknela, czekam"
        db.mark_deleted(post["nr"], post["h"], post["id"])
        _oznacz(post["id"], "deleted", "opinia usunieta")
        domena = _pole(post["id"], ("strona", "domena"))
        try:
            n = await asyncio.to_thread(unique_log.bump, domena, -1)
            print("   [licznik]", domena, "->", n)
        except Exception as e:
            print("   [licznik] blad:", type(e).__name__, str(e)[:120])
        return "usunieta"

    if "trustpilot" in tresc or "recenzj" in tresc or "opini" in tresc:
        db.mark_visible(post["nr"], post["id"])
        _oznacz(post["id"], "done", "")
        return "widoczna"

    return "retry"


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--once", action="store_true")
    a = ap.parse_args()

    p = await async_playwright().start()
    b = await p.chromium.launch(headless=True, args=ARGS)
    ctx = await b.new_context(user_agent=UA, locale="pl-PL",
                              timezone_id="Europe/Warsaw",
                              viewport={"width": 1366, "height": 900},
                              proxy=_proxy())
    page = await ctx.new_page()
    try:
        while True:
            if a.once:
                rows = db.conn().execute(
                    "SELECT * FROM posts WHERE state='posted'"
                    " ORDER BY check_at LIMIT ?", (a.limit,)).fetchall()
            else:
                rows = db.pending_checks(a.limit)
            if not rows:
                print("brak opinii do sprawdzenia")
                if a.once:
                    return
                await asyncio.sleep(600)
                continue
            for post in rows:
                wynik = await one(page, post)
                print(post["id"], (post["url"] or "-")[:70], "->", wynik)
                await page.wait_for_timeout(3000)
            if a.once:
                return
            await asyncio.sleep(600)
    finally:
        try:
            await ctx.close()
        except Exception:
            pass
        try:
            await b.close()
        except Exception:
            pass
        await p.stop()


if __name__ == "__main__":
    asyncio.run(main())
