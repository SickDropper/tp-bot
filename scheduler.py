import asyncio

import loopfix  # noqa: F401
import random
import shutil
from datetime import datetime
from zoneinfo import ZoneInfo

import config, db, logsetup, verify, warmbrowse
from ip_pool import Pool, PoolExhausted
from orchestrator import RetryNewIdentity, one_review, warm_one
from providers import Provider
from targets import load


def outside_hours(tz):
    h = datetime.now(ZoneInfo(tz)).hour
    return not (config.QUIET[0] <= h < config.QUIET[1])


def sprzataj_warm():
    for i in db.prune_warm(config.WARM_TTL_DAYS):
        shutil.rmtree(config.PROFILE_DIR + "/" + i, ignore_errors=True)
    for i in db.prune_used(config.PROFILE_KEEP_DAYS):
        shutil.rmtree(config.PROFILE_DIR + "/" + i, ignore_errors=True)


async def dolewaj_warm(pool, targets):
    if not config.WARM:
        return
    kandydaci = random.sample(targets, min(len(targets), 10))
    for t in kandydaci:
        cc = t["market"]["cc"]
        if db.warm_pending(cc) >= config.WARM_TARGET:
            continue
        if outside_hours(t["market"]["tz"]):
            continue
        try:
            if await warm_one(t, pool):
                return
        except Exception as e:
            print("   [warm-blok]", t["nr"], type(e).__name__, str(e)[:110])
            return


async def przegladaj(pool, targets):
    if not config.WARM:
        return
    row = db.warm_browse_candidate(config.WARM_BROWSE_GAP_H)
    if not row:
        return
    t = next((x for x in targets if x["nr"] == row["target_nr"]), None)
    if not t:
        return
    try:
        await warmbrowse.browse(row, t["market"], pool, t)
        print("   [browse] sesja", row["target_nr"],
              "lacznie", (row["warm_sessions"] or 0) + 1)
    except Exception as e:
        print("   [browse-blok]", row["target_nr"], type(e).__name__, str(e)[:110])


async def potwierdzaj(pool, targets):
    for vq in db.verify_due(4):
        row = db.conn().execute(
            "SELECT * FROM identities WHERE id=?", (vq["identity_id"],)).fetchone()
        if not row:
            db.verify_set(vq["id"], "gone", "brak konta")
            continue
        t = next((x for x in targets if x["nr"] == row["target_nr"]), None)
        if not t:
            db.verify_set(vq["id"], "gone", "brak targetu")
            continue
        try:
            await verify.run_one(vq, row, t["market"], pool)
        except Exception as e:
            print("   [verify-blok]", vq["mail"], type(e).__name__, str(e)[:110])
            db.verify_set(vq["id"], "wait", str(e)[:120])


async def run():
    logsetup.setup()
    if not (config.PROXY_USER and config.PROXY_PASS):
        print("[proxy] BRAK PROXY_USER/PROXY_PASS w .env - pula padnie")
    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))
    targets = await load()
    db.seed(targets)
    db.prune_leases()
    sprzataj_warm()
    licznik = 0
    while True:
        if db.gb_month() >= config.GB_ALARM_GB:
            print("[gb] miesieczny limit", round(db.gb_month(), 1), "GB")
            await asyncio.sleep(1800)
            continue
        db.prune_outbox()
        if db.posted_today() >= config.MAX_PER_DAY:
            await asyncio.sleep(600)
            continue
        await potwierdzaj(pool, targets)
        batch = db.due_targets(targets, limit=5)
        if not batch:
            await dolewaj_warm(pool, targets)
            await przegladaj(pool, targets)
            await asyncio.sleep(900)
            continue
        await dolewaj_warm(pool, targets)
        await przegladaj(pool, targets)
        t = batch[0]
        if outside_hours(t["market"]["tz"]):
            await asyncio.sleep(600)
            continue
        try:
            await asyncio.wait_for(one_review(t, pool), config.REVIEW_TIMEOUT)
        except asyncio.TimeoutError:
            print("timeout", t["nr"])
            db.quarantine(t["nr"], 6)
        except RetryNewIdentity:
            await asyncio.sleep(120)
            try:
                await asyncio.wait_for(one_review(t, pool), config.REVIEW_TIMEOUT)
            except Exception as e:
                print("druga proba padla", t["nr"], e)
                db.quarantine(t["nr"])
        except PoolExhausted:
            print("pula pusta", t["market"]["cc"])
            db.quarantine(t["nr"], 12)
        except Exception as e:
            print("blad", t["nr"], e)
            db.quarantine(t["nr"])
        licznik += 1
        if licznik % 10 == 0:
            sprzataj_warm()
        await asyncio.sleep(random.uniform(*config.SPACING))


if __name__ == "__main__":
    asyncio.run(run())
