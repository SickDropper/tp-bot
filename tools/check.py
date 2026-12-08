# -*- coding: utf-8 -*-
"""Kontrola zycia opinii. Zniknieta po 7 dniach -> -1 w liczniku."""
import argparse
import asyncio
import json
import random
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import unquote, urlsplit

from patchright.async_api import async_playwright

import browser, config, db, identity, outbox, unique_log
from ip_pool import Pool
from providers import Provider
from targets import MARKETS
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


def _brak(kod, tytul, tresc):
    if kod in (404, 410):
        return True
    return any(k in tresc or k in tytul for k in (
        "404", "ups!", "nie znaleziono", "nie została znaleziona",
        "page not found", "strona, której szukasz", "not found"))


async def _autor(post):
    """Sprawdza opinie zalogowany jako autor, z profilu tozsamosci."""
    ident_id = post["identity_id"]
    if not ident_id:
        r = db.conn().execute(
            "SELECT json_extract(payload,'$.email') e FROM outbox"
            " WHERE json_extract(payload,'$.post_id')=? LIMIT 1",
            (post["id"],)).fetchone()
        if r and r["e"]:
            i = db.conn().execute("SELECT id FROM identities WHERE email=?"
                                  " ORDER BY created_at DESC LIMIT 1",
                                  (r["e"],)).fetchone()
            ident_id = i["id"] if i else None
    if not ident_id:
        return None
    row = db.conn().execute("SELECT * FROM identities WHERE id=?",
                            (ident_id,)).fetchone()
    if not row:
        return None
    hist = db.conn().execute(
        "SELECT market FROM target_history WHERE identity_id=?"
        " ORDER BY id DESC LIMIT 1", (ident_id,)).fetchone()
    if not hist or hist["market"] not in MARKETS:
        return None
    ident = identity.restore(row, MARKETS[hist["market"]])
    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))
    lease = await pool.acquire(ident["cc"], ident["id"], set(), (),
                               mobile_first=False)
    ident["ip"] = lease.ip
    ctx = None
    try:
        ctx = await browser.launch(ident, lease)
        page = ctx.pages[0]
        await page.goto(post["url"], wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(3500)
        tresc = (await page.evaluate(
            "() => document.body ? document.body.innerText : ''")).lower()
        if any(k in tresc for k in ("została usunięta", "została zdjęta",
                                    "has been removed", "nie ma już")):
            return "usunieta"
        if any(k in tresc for k in ("oczekując", "pending", "w trakcie weryfikacji",
                                    "being verified", "read more")):
            return "oczekuje"
        zaczep = " ".join(_pole(post["id"], ("text", "tresc")).lower().split())[:45]
        if zaczep and zaczep in tresc:
            return "widoczna"
        return "nieznane"
    except Exception as e:
        print("   [autor]", type(e).__name__, str(e)[:120])
        return None
    finally:
        if ctx:
            try:
                await ctx.close()
                browser.trim(config.PROFILE_DIR + "/" + ident["id"])
            except Exception:
                pass
            try:
                await ctx.close()
            except Exception:
                pass
        try:
            await pool.burn(lease)
        except Exception:
            pass
        try:
            await browser.shutdown()
        except Exception:
            pass


async def _czekaj_na_profil(page, post, powod):
    wynik = await _autor(post)
    if wynik == "widoczna":
        db.mark_visible(post["nr"], post["id"])
        if not post["confirmed_at"]:
            db.mark_confirmed(post["nr"], post["id"])
            try:
                n = await asyncio.to_thread(
                    unique_log.bump,
                    _pole(post["id"], ("strona", "domena")), 1)
                print("   [licznik]", n)
            except Exception as e:
                print("   [licznik]", type(e).__name__, str(e)[:120])
            if not db.verify_wait(post["identity_id"]):
                import shutil as _sh
                _sh.rmtree(config.PROFILE_DIR + "/" + post["identity_id"],
                           ignore_errors=True)
            dni = random.randint(*config.RECHECK_DAYS)
            nxt = (_now() + timedelta(days=dni)).isoformat(timespec="seconds")
            db.conn().execute("UPDATE posts SET check_at=? WHERE id=?",
                              (nxt, post["id"]))
            db.conn().commit()
        _oznacz(post["id"], "done", "")
        return "widoczna (autor)"
    if wynik == "usunieta":
        db.mark_deleted(post["nr"], post["h"], post["id"])
        _oznacz(post["id"], "deleted", "opinia usunieta")
        try:
            n = await asyncio.to_thread(unique_log.set_deleted,
                                        unique_log.deleted_count())
            print("   [usuniete]", n)
        except Exception as e:
            print("   [usuniete]", type(e).__name__, str(e)[:120])
        try:
            n = await asyncio.to_thread(unique_log.bump,
                                        _pole(post["id"], ("strona", "domena")), -1)
            print("   [licznik]", n)
        except Exception:
            pass
        return "usunieta (autor)"
    if wynik == "oczekuje":
        nxt = (_now() + timedelta(hours=config.CHECK_PENDING_H)
               ).isoformat(timespec="seconds")
        db.conn().execute("UPDATE posts SET check_at=? WHERE id=?",
                          (nxt, post["id"]))
        db.conn().commit()
        return "oczekuje (autor)"
    link = await _rozwiąż(page, post)
    if link:
        db.conn().execute("UPDATE posts SET url=? WHERE id=?", (link, post["id"]))
        db.conn().commit()
        return "url poprawiony"
    if _wiek(post) >= config.POST_TTL_DAYS * 86400:
        db.mark_deleted(post["nr"], post["h"], post["id"])
        _oznacz(post["id"], "deleted", "opinia usunieta")
        try:
            n = await asyncio.to_thread(unique_log.set_deleted,
                                        unique_log.deleted_count())
            print("   [usuniete]", n)
        except Exception as e:
            print("   [usuniete]", type(e).__name__, str(e)[:120])
        nxt = (_now() + timedelta(days=config.RECHECK_DAYS[1])
               ).isoformat(timespec="seconds")
        db.conn().execute("UPDATE posts SET check_at=? WHERE id=?",
                          (nxt, post["id"]))
        db.conn().commit()
        return "usunieta"
    nxt = (_now() + timedelta(hours=config.CHECK_PENDING_H)
           ).isoformat(timespec="seconds")
    db.conn().execute("UPDATE posts SET check_at=? WHERE id=?", (nxt, post["id"]))
    db.conn().commit()
    return "oczekuje (" + powod + ")"


async def one(page, post):
    url = post["url"] or ""

    if not url or "/submitted/" in url:
        url = await _rozwiąż(page, post)
        if not url:
            return await _czekaj_na_profil(page, post, "brak url")

    kod, tytul, tresc = 0, "", ""
    for proba in range(2):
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
        if not _brak(kod, tytul, tresc):
            break
        if proba == 1 or post["identity_id"]:
            break
        nowy = await _rozwiąż(page, post)
        if not nowy:
            break
        url = nowy

    if _brak(kod, tytul, tresc):
        return await _czekaj_na_profil(page, post, "404")

    if any(k in tresc for k in ("oczekując", "oczekuje", "pending",
                                "not yet published", "w trakcie weryfikacji")):
        return await _czekaj_na_profil(page, post, "oczekuje")

    zaczep = " ".join(_pole(post["id"], ("text", "tresc")).lower().split())[:45]
    trafiona = bool(zaczep) and zaczep in tresc
    mocne = any(k in tresc for k in ("data doświadczenia", "zweryfikowana",
                                     "przydatna", "udostępnij", "oznacz jako"))
    if trafiona or mocne:
        db.mark_visible(post["nr"], post["id"])
        if not post["confirmed_at"]:
            db.mark_confirmed(post["nr"], post["id"])
            dni = random.randint(*config.RECHECK_DAYS)
            nxt = (_now() + timedelta(days=dni)).isoformat(timespec="seconds")
            db.conn().execute("UPDATE posts SET check_at=? WHERE id=?",
                              (nxt, post["id"]))
            db.conn().commit()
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
                    "SELECT * FROM posts WHERE state IN ('posted','visible')"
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
            await browser.shutdown()
        except Exception:
            pass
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
