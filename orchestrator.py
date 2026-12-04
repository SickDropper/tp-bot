import asyncio
import random
import secrets
import shutil

import browser, config, content, db, fp_inject, outbox, unique_log
from identity import build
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


async def one_review(target, pool, attempt=0):
    market, market_key = next_market(target)
    hist = db.last_identities(target["nr"], 5)
    avoid = {r["device_id"] for r in hist}
    forbidden = {r["asn"] for r in hist}
    forbidden_domains = {r["email_domain"] for r in hist}

    ident = build(target["nr"], market, avoid, db.names_on_target(target["nr"]))
    lease = await pool.acquire(ident["cc"], ident["id"], forbidden,
                               target.get("fallback_cc", ()))
    ident["ip"] = lease.ip
    box = Mailbox(proxy=lease.url)
    ctx = None
    oid = None
    code_task = None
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
        body = content.pick(target, db.seen(), _rnd())
        if not body.get("days_back"):
            body["days_back"] = _rnd().randint(*config.EXP_DAYS)
        if "incentivized" not in body:
            body["incentivized"] = _rnd().random() < config.INCENTIVE_P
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

        url = await browser.submit(page)
        pid = db.note_posted(target["nr"], body, url)
        outbox.finish(oid, "done", review_url=url, post_id=pid)
        db.record_identity(target["nr"], ident, lease, market_key)
        try:
            await asyncio.to_thread(unique_log.bump, target["domain"], 1)
        except Exception as e:
            print("   [licznik]", type(e).__name__, str(e)[:120])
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
            await pool.burn(lease)
        except Exception:
            pass
        try:
            await box.close()
        except Exception:
            pass
        shutil.rmtree(config.PROFILE_DIR + "/" + ident["id"], ignore_errors=True)
