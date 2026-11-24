import asyncio, random, secrets, shutil

import browser, config, content, db, fp_inject, outbox
from identity import build
from ip_pool import IpDrift
from mailbox import MailTimeout, Mailbox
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
    hist = db.last_identities(target["nr"], 2)
    avoid = {r["device_id"] for r in hist}
    forbidden = {r["asn"] for r in hist}
    forbidden_domains = {r["email_domain"] for r in hist}

    ident = build(target["nr"], market, avoid)
    lease = await pool.acquire(ident["cc"], ident["id"], forbidden)
    ident["ip"] = lease.ip
    box = Mailbox(proxy=lease.url)
    ctx = None
    oid = None
    try:
        await box.create(forbidden=forbidden_domains)
        ident["email"] = box.address

        try:
            db.assert_fresh(target["nr"], ident, lease)
        except db.Stale:
            if attempt < 3:
                await pool.burn(lease)
                await box.close()
                return await one_review(target, pool, attempt + 1)
            raise

        db.save_identity(ident)
        body = content.pick(target, db.used_hashes(target["nr"]), _rnd())
        oid = outbox.start(ident, target, lease, body)

        ctx = await browser.launch(ident, lease)
        page = ctx.pages[0]

        code_task = asyncio.create_task(box.wait_code())
        page = await browser.signup(page, ident, code_task)
        await browser.open_evaluate(page, target)
        await browser.fill_review(page, body.get("stars") or content.stars(), body)

        await pool.confirm(lease)
        if config.DRYRUN:
            outbox.finish(oid, "pending", "dryrun")
            return None

        url = await browser.submit(page)
        outbox.finish(oid, "done", review_url=url)
        db.mark_hash(target["nr"], body["h"])
        db.mark_done(target["nr"])
        db.record_identity(target["nr"], ident, lease, market_key)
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
            await pool.burn(lease)
        except Exception:
            pass
        try:
            await box.close()
        except Exception:
            pass
        shutil.rmtree(config.PROFILE_DIR + "/" + ident["id"], ignore_errors=True)
