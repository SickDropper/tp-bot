import asyncio
import random
import secrets
import shutil
from datetime import datetime, timedelta, timezone

import browser, config, content, db, fp_inject, identity, outbox, prep, unique_log
from ip_pool import IpDrift
from mailbox import MailPoolEmpty, MailTimeout, Mailbox
from targets import MARKETS


class RetryNewIdentity(Exception):
    pass


def _rnd():
    return random.Random(secrets.randbits(32))


def next_market(target):
    if target["market_key"] != "BE":
        return target["market"], target["market_key"]
    last = db.last_identities(target["nr"], 1)
    if last and last[0]["market"] == "BE_NL":
        return MARKETS["BE_FR"], "BE_FR"
    return MARKETS["BE_NL"], "BE_NL"


def _profil(ident):
    return config.PROFILE_DIR + "/" + ident["id"]


async def _body(target, rnd):
    body = content.pick(target, db.seen(), db.recent_stars(target["nr"]), rnd,
                        db.star_hist(target["nr"]))
    if not body.get("days_back"):
        body["days_back"] = rnd.randint(*config.EXP_DAYS)
    if "incentivized" not in body:
        body["incentivized"] = rnd.random() < config.INCENTIVE_P
    return body


async def _wypelnij(page, target, ident, lease, body):
    await browser.open_evaluate(page, target)
    await browser.assert_target(page, target)
    await browser.fill_review(page, body.get("stars") or content.stars(), body,
                              body["days_back"], body["incentivized"])
    await pool.confirm(lease)


async def warm_one(target, pool, attempt=0):
    """Zaklada konto i zostawia je na dwa, trzy dni. Zwraca True, gdy zalozone."""
    market, market_key = next_market(target)
    if db.warm_pending(market["cc"]) >= config.WARM_TARGET:
        return False

    hist = db.last_identities(target["nr"], 5)
    avoid = {r["device_id"] for r in hist}
    forbidden = {r["asn"] for r in hist}
    forbidden_domains = {r["email_domain"] for r in hist}

    ident = identity.build(target["nr"], market, avoid, db.names_on_target(target["nr"]))
    lease = await pool.acquire(ident["cc"], ident["id"], forbidden,
                               target.get("fallback_cc", ()))
    ident["ip"] = lease.ip
    box = Mailbox(proxy=lease.url, name=ident["name"])
    ctx = None
    code_task = None
    ok = False
    try:
        await box.create(forbidden=forbidden_domains)
        ident["email"] = box.address
        ident["email_domain"] = box.address.split("@", 1)[1].lower()
        ident["mail_kind"] = box.provider

        try:
            db.assert_fresh(target["nr"], ident, lease)
        except db.Stale as e:
            if attempt < 3:
                await pool.burn(lease)
                await box.close()
                return await warm_one(target, pool, attempt + 1)
            raise

        ctx = await browser.launch(ident, lease)
        page = ctx.pages[0]
        code_task = asyncio.create_task(box.wait_code())
        await browser.signup(page, ident, code_task)
        dni = _rnd().randint(*config.WARM_AGE_DAYS)
        gotowe = (datetime.now(timezone.utc) + timedelta(days=dni)).isoformat()
        db.save_identity(ident, state="warm", ready_at=gotowe)
        ok = True
        print("   [warm] konto na", dni, "dni", target["nr"], ident["email_domain"])
        return True
    finally:
        if code_task and not code_task.done():
            code_task.cancel()
        if ctx:
            try:
                await ctx.close()
            except Exception:
                pass
            try:
                browser.trim(_profil(ident))
            except Exception:
                pass
        try:
            await pool.burn(lease)
        except Exception:
            pass
        try:
            await box.close()
        except Exception:
            pass
        if not ok:
            shutil.rmtree(_profil(ident), ignore_errors=True)


async def _one_warm(target, pool, row, market, market_key):
    ident = identity.restore(row, market)
    forbidden = {r["asn"] for r in db.last_identities(target["nr"], 5)}
    lease = await pool.acquire(ident["cc"], ident["id"], forbidden,
                               target.get("fallback_cc", ()))
    ident["ip"] = lease.ip
    ctx = None
    oid = None
    body = None
    zostaw = False
    try:
        ctx = await browser.launch(ident, lease)
        page = ctx.pages[0]
        if not await browser.stan_konta(page, ident):
            print("   [warm] wylogowane, loguje ponownie")
            page = await prep.zaloguj(page, ident, target)
        await browser.open_evaluate(page, target)

        if await page.locator("textarea").count() == 0:
            await browser.dismiss_consent(page)
            if await page.locator("textarea").count() == 0:
                print("   [warm] konto wylogowane, loguje ponownie")
                try:
                    page = await prep.zaloguj(page, ident, target)
                except Exception as e:
                    db.warm_drop(ident["id"], "dead")
                    raise RetryNewIdentity from e
        if await page.locator("textarea").count() == 0:
            db.warm_drop(ident["id"], "dead")
            raise RetryNewIdentity

        body = await _body(target, _rnd())
        oid = outbox.start(ident, target, lease, body, market_key)
        await browser.assert_target(page, target)
        await browser.fill_review(page, body.get("stars") or content.stars(), body,
                                  body["days_back"], body["incentivized"])
        await pool.confirm(lease)
        if config.DRYRUN:
            outbox.finish(oid, "pending", "dryrun")
            return None
        znane = {r["url"] for r in db.conn().execute(
            "SELECT url FROM posts WHERE nr=? AND url<>''", (target["nr"],))}
        url = await browser.submit(page, znane)
        pid = db.note_posted(target["nr"], body, url, ident["id"])
        outbox.finish(oid, "done", review_url=url, post_id=pid)
        db.record_identity(target["nr"], ident, lease, market_key)
        db.warm_drop(ident["id"], "used")
        db.verify_add(ident["id"], pid, ident["email"], url)
        zostaw = True
        print("   [warm] uzyte konto wieku",
              round(db.warm_age_days(ident["id"]), 1), "dni")
        return url
    except IpDrift:
        if oid: outbox.finish(oid, "geo_fail", "ip drift")
        raise RetryNewIdentity
    except MailTimeout:
        if oid: outbox.finish(oid, "mail_timeout", "brak kodu")
        raise RetryNewIdentity
    except fp_inject.FpMismatch as e:
        if oid: outbox.finish(oid, "geo_fail", "fp: " + str(e))
        raise RetryNewIdentity
    except browser.LeakError as e:
        if oid: outbox.finish(oid, "geo_fail", "leak: " + str(e))
        raise RetryNewIdentity
    except browser.WrongTarget as e:
        if oid: outbox.finish(oid, "wrong_target", str(e)[:180])
        raise RetryNewIdentity
    except browser.Captcha:
        if oid: outbox.finish(oid, "captcha")
        raise
    except Exception as e:
        if oid: outbox.finish(oid, "submit_fail", str(e)[:200])
        raise
    finally:
        if ctx:
            try:
                await ctx.close()
            except Exception:
                pass
            try:
                browser.trim(_profil(ident))
            except Exception:
                pass
        try:
            await pool.burn(lease)
        except Exception:
            pass
        if not zostaw:
            shutil.rmtree(_profil(ident), ignore_errors=True)


async def one_review(target, pool, attempt=0):
    if config.WARM:
        row = db.prepped_ready(target["market"]["cc"])
        if row is None and target["market_key"] == "BE":
            row = db.prepped_ready(MARKETS["BE_NL"]["cc"])
        if row is None and config.PREP_STRICT:
            return None
        if row is not None:
            market = target["market"]
            klucz = target["market_key"]
            try:
                return await _one_warm(target, pool, row, market, klucz)
            except RetryNewIdentity:
                if attempt < 2:
                    return await one_review(target, pool, attempt + 1)
                raise
            except content.ContentExhausted:
                raise

    market, market_key = next_market(target)
    hist = db.last_identities(target["nr"], 5)
    avoid = {r["device_id"] for r in hist}
    forbidden = {r["asn"] for r in hist}
    forbidden_domains = {r["email_domain"] for r in hist}

    ident = identity.build(target["nr"], market, avoid, db.names_on_target(target["nr"]))
    lease = await pool.acquire(ident["cc"], ident["id"], forbidden,
                               target.get("fallback_cc", ()))
    ident["ip"] = lease.ip
    box = Mailbox(proxy=lease.url, name=ident["name"])
    ctx = None
    oid = None
    code_task = None
    zostaw = False
    try:
        await box.create(forbidden=forbidden_domains)
        ident["email"] = box.address
        ident["email_domain"] = box.address.split("@", 1)[1].lower()
        ident["mail_kind"] = box.provider

        try:
            db.assert_fresh(target["nr"], ident, lease)
        except db.Stale as e:
            if attempt < 3:
                print("   [stale]", e)
                await pool.burn(lease)
                await box.close()
                return await one_review(target, pool, attempt + 1)
            raise

        db.save_identity(ident)
        body = await _body(target, _rnd())
        oid = outbox.start(ident, target, lease, body, market_key)

        ctx = await browser.launch(ident, lease)
        page = ctx.pages[0]

        code_task = asyncio.create_task(box.wait_code())
        page = await browser.signup(page, ident, code_task)
        await browser.warmup(page, target)
        await browser.open_evaluate(page, target)
        await browser.assert_target(page, target)
        await browser.fill_review(page, body.get("stars") or content.stars(), body,
                                  body["days_back"], body["incentivized"])

        await pool.confirm(lease)
        if config.DRYRUN:
            outbox.finish(oid, "pending", "dryrun")
            return None

        znane = {r["url"] for r in db.conn().execute(
            "SELECT url FROM posts WHERE nr=? AND url<>''", (target["nr"],))}
        url = await browser.submit(page, znane)
        pid = db.note_posted(target["nr"], body, url, ident["id"])
        outbox.finish(oid, "done", review_url=url, post_id=pid)
        db.record_identity(target["nr"], ident, lease, market_key)
        db.verify_add(ident["id"], pid, ident["email"], url)
        db.warm_drop(ident["id"], "used")
        zostaw = True
        return url
    except IpDrift:
        if oid: outbox.finish(oid, "geo_fail", "ip drift")
        raise RetryNewIdentity
    except MailTimeout:
        if oid: outbox.finish(oid, "mail_timeout", "brak kodu")
        raise RetryNewIdentity
    except MailPoolEmpty:
        if oid: outbox.finish(oid, "mail_timeout", "pula maili pusta")
        raise
    except fp_inject.FpMismatch as e:
        if oid: outbox.finish(oid, "geo_fail", "fp: " + str(e))
        raise RetryNewIdentity
    except browser.LeakError as e:
        if oid: outbox.finish(oid, "geo_fail", "leak: " + str(e))
        raise RetryNewIdentity
    except browser.WrongTarget as e:
        if oid: outbox.finish(oid, "wrong_target", str(e)[:180])
        raise RetryNewIdentity
    except content.ContentExhausted as e:
        if oid: outbox.finish(oid, "abandoned", "bank wyczerpany: " + str(e))
        raise
    except browser.Captcha:
        if oid: outbox.finish(oid, "captcha")
        raise
    except Exception as e:
        if oid: outbox.finish(oid, "submit_fail", str(e)[:200])
        raise
    finally:
        if code_task and not code_task.done():
            code_task.cancel()
        if ctx:
            try:
                await ctx.close()
            except Exception:
                pass
            try:
                browser.trim(_profil(ident))
            except Exception:
                pass
        try:
            await pool.burn(lease)
        except Exception:
            pass
        try:
            await box.close()
        except Exception:
            pass
        if not zostaw:
            shutil.rmtree(_profil(ident), ignore_errors=True)
