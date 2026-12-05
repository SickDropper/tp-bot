import asyncio

import loopfix  # noqa: F401
import random
import shutil
from datetime import datetime
from zoneinfo import ZoneInfo

import config, db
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


async def run():
    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))
    targets = await load()
    db.seed(targets)
    db.prune_leases()
    sprzataj_warm()
    licznik = 0
    while True:
        if db.posted_today() >= config.MAX_PER_DAY:
            await asyncio.sleep(600)
            continue
        batch = db.due_targets(targets, limit=5)
        if not batch:
            await dolewaj_warm(pool, targets)
            await asyncio.sleep(900)
            continue
        await dolewaj_warm(pool, targets)
        t = batch[0]
        if outside_hours(t["market"]["tz"]):
            await asyncio.sleep(600)
            continue
        try:
            await one_review(t, pool)
        except RetryNewIdentity:
            try:
                await one_review(t, pool)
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
