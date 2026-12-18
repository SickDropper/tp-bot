# -*- coding: utf-8 -*-
"""Opinia przygotowawcza u obcego biznesu, zeby konto mialo historie."""
import asyncio
import json
import random

import browser, config, db, identity, prep_content
from ip_pool import IpDrift
from mailbox import Mailbox

_CELE = None


def _cele():
    global _CELE
    if _CELE is None:
        with open(config.PREP_TARGETS, encoding="utf-8") as f:
            _CELE = json.load(f)
    return _CELE


def _cel(wpis, market):
    d = wpis["domain"]
    return {"nr": 0, "domain": d,
            "evaluate": "https://www.trustpilot.com/evaluate/" + d,
            "profile": wpis.get("profile")
            or "https://www.trustpilot.com/review/" + d,
            "market": market, "market_key": ""}


def _wybierz(market, target):
    bank = _cele()
    lista = bank.get((market.get("cc") or "").lower())
    if not lista:
        lista = bank.get((market.get("lang") or "").lower())
    lista = lista or bank.get("default") or []
    lista = [p for p in lista
             if p.get("domain") and p["domain"] != target.get("domain")]
    if not lista:
        raise RuntimeError("brak celow prep dla rynku "
                           + str(market.get("cc")) + "/" + str(market.get("lang")))
    return random.choice(lista)


def skrzynka(adres):
    """Skrzynka istniejacego konta, bez tworzenia nowej."""
    row = db.pick_mail_cred(adres)
    if not row:
        return None
    box = Mailbox()
    box.address = adres
    box._host = row["host"] or "imap.gmail.com"
    baza = row["user"]
    if not baza and "@gmail.com" in adres.lower() and "+" in adres:
        baza = adres.split("+", 1)[0] + "@gmail.com"
    box._cred = (baza or adres, row["password"] or "")
    box._oauth = bool(row["oauth"])
    return box


async def zaloguj(page, ident, cel):
    """Konto wylogowane: test skrzynki, logowanie, powrot na forme."""
    box = skrzynka(ident["email"])
    if box is None:
        raise RuntimeError("konto wylogowane, brak skrzynki w bazie")
    try:
        await asyncio.to_thread(box._imap_check)
    except Exception as e:
        tekst = str(e)
        if ("Connection closed" in tekst or "Target closed" in tekst
                or "driver" in tekst.lower()):
            browser.reset_driver()
            db.conn().execute("UPDATE identities SET ready_at=? WHERE id=?",
                              (db.now(), ident["id"]))
            db.conn().commit()
            print("   [prep] sterownik padl, konto bez kary")
            raise
        try:
            await box.close()
        except Exception:
            pass
        raise RuntimeError("skrzynka nie odpowiada: " + type(e).__name__
                           + ": " + str(e)[:80])
    task = asyncio.create_task(box.wait_code())
    try:
        page = await browser.signup(page, ident, task)
    finally:
        if not task.done():
            task.cancel()
        try:
            await box.close()
        except Exception:
            pass
    await browser.open_evaluate(page, cel)
    return page


async def _wylogowany(page):
    try:
        if "users/connect" in page.url:
            return True
        if await page.locator(browser.EMAIL_SEL).count():
            return True
        if await page.locator('button:has-text("Continue with email")').count():
            return True
    except Exception:
        pass
    return False


async def run_one(row, market, pool, target):
    ident = identity.restore(row, market)
    forbidden = {r["asn"] for r in db.last_identities(row["target_nr"], 5)}
    lease = await pool.acquire(ident["cc"], ident["id"], forbidden, ())
    ident["ip"] = lease.ip
    ctx = None
    try:
        cel = _cel(_wybierz(market, target), market)
        body = prep_content.pick(market.get("lang"))
        ctx = await browser.launch(ident, lease)
        page = ctx.pages[0]
        if not await browser.stan_konta(page, ident):
            print("   [prep] wylogowane, loguje ponownie")
            page = await zaloguj(page, ident, cel)
        await browser.open_evaluate(page, cel)
        if await _wylogowany(page):
            print("   [prep] _wylogowany: True")
            print("   [prep] konto wylogowane, loguje ponownie")
            page = await zaloguj(page, ident, cel)
        await browser.assert_target(page, cel)
        await browser.fill_review(page, body["stars"], body, body["days_back"],
                                  False)
        await pool.confirm(lease)
        if config.DRYRUN:
            db.prep_delay(ident["id"], 1)
            return None
        znane = {r["url"] for r in db.conn().execute(
            "SELECT url FROM posts WHERE identity_id=? AND url<>''",
            (ident["id"],))}
        url = await browser.submit(page, znane)
        db.note_prep(ident, cel["domain"], body, url)
        db.prep_done(ident["id"], random.uniform(*config.MAIN_AFTER_PREP_H))
        print("   [prep] historia u", cel["domain"], "->", ident["email"])
        return url
    except (IpDrift, browser.Captcha):
        db.prep_delay(ident["id"], 6)
        raise
    except Exception as e:
        if (row["prep_tries"] or 0) + 1 >= config.PREP_TRIES_MAX:
            db.warm_drop(ident["id"], "dead")
            print("   [prep] konto padlo po probach", ident["email"], str(e)[:90])
        else:
            db.prep_delay(ident["id"], 12)
        raise
    finally:
        if ctx:
            try:
                await ctx.close()
            except Exception:
                pass
            try:
                browser.trim(config.PROFILE_DIR + "/" + ident["id"])
            except Exception:
                pass
        try:
            await pool.burn(lease)
        except Exception:
            pass
