import asyncio

import loopfix  # noqa: F401
import random
import shutil
from datetime import datetime
from zoneinfo import ZoneInfo

import alerts, config, db, logsetup, mailbox, prep, verify, warmbrowse
from ip_pool import Pool, PoolExhausted
from orchestrator import RetryNewIdentity, one_review, warm_one
from providers import Provider
from targets import load


def outside_hours(tz):
    h = datetime.now(ZoneInfo(tz)).hour
    return not (config.QUIET[0] <= h < config.QUIET[1])


def sprawdz_dysk():
    import shutil as _sh
    try:
        wolne = _sh.disk_usage('.').free / (1024 ** 3)
    except Exception:
        return
    if wolne < config.DISK_ALERT_GB:
        alerts.alert("disk_low", "wolne miejsce: " + str(round(wolne, 1))
                     + " GB")
    else:
        alerts.resolve("disk_low")


def sprawdz_maile():
    ile = mailbox.pool_left()
    if ile > max(config.MAIL_ALERT_AT):
        for prog in config.MAIL_ALERT_AT:
            alerts.resolve("mail_pool_" + str(prog))
        return
    for prog in config.MAIL_ALERT_AT:
        if ile <= prog:
            alerts.alert("mail_pool_" + str(prog),
                         "zostalo " + str(ile) + " wolnych gmaili")


def sprzataj_debug(dni=2):
    import os as _os
    import time as _t
    katalog = config.DEBUG_DIR
    if not _os.path.isdir(katalog):
        return
    prog = _t.time() - dni * 86400
    for f in _os.listdir(katalog):
        fp = _os.path.join(katalog, f)
        try:
            if _os.path.getmtime(fp) < prog:
                _os.remove(fp)
        except Exception:
            pass


def sprzataj_warm():
    for i in db.prune_warm(config.WARM_TTL_DAYS):
        shutil.rmtree(config.PROFILE_DIR + "/" + i, ignore_errors=True)
    for i in db.prune_used(config.PROFILE_KEEP_DAYS):
        shutil.rmtree(config.PROFILE_DIR + "/" + i, ignore_errors=True)


async def przygotowuj(pool, targets):
    """Opinie przygotowawcze u obcych biznesow, zanim konto pojdzie na nasz target."""
    if not config.PREP:
        return
    zrobione = 0
    for row in db.prep_ready(6):
        if zrobione >= config.PREP_PER_CYCLE:
            return
        t = next((x for x in targets if x["nr"] == row["target_nr"]), None)
        if not t:
            db.prep_delay(row["id"], 24)
            continue
        if outside_hours(t["market"]["tz"]):
            continue
        try:
            await prep.run_one(row, t["market"], pool, t)
            zrobione += 1
        except Exception as e:
            print("   [prep-blok]", row["target_nr"], type(e).__name__,
                  str(e)[:110])


async def przygotowuj(pool, targets):
    """Opinie przygotowawcze u obcych biznesow, zanim konto pojdzie na nasz target."""
    if not config.PREP:
        return
    zrobione = 0
    for row in db.prep_ready(6):
        if zrobione >= config.PREP_PER_CYCLE:
            return
        t = next((x for x in targets if x["nr"] == row["target_nr"]), None)
        if not t:
            db.prep_delay(row["id"], 24)
            continue
        if outside_hours(t["market"]["tz"]):
            continue
        try:
            await prep.run_one(row, t["market"], pool, t)
            zrobione += 1
        except Exception as e:
            print("   [prep-blok]", row["target_nr"], type(e).__name__,
                  str(e)[:110])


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


async def worker(pool, targets, zajete):
    while True:
        if db.posted_today() >= config.MAX_PER_DAY:
            await asyncio.sleep(120)
            continue
        batch = db.due_targets(targets, limit=8)
        t = next((x for x in batch if x["nr"] not in zajete
                  and not outside_hours(x["market"]["tz"])), None)
        if t is None:
            await asyncio.sleep(45)
            continue
        zajete.add(t["nr"])
        try:
            await asyncio.wait_for(one_review(t, pool), config.REVIEW_TIMEOUT)
        except asyncio.TimeoutError:
            print("timeout", t["nr"])
            db.quarantine(t["nr"], 6)
        except RetryNewIdentity:
            await asyncio.sleep(90)
            try:
                await asyncio.wait_for(one_review(t, pool), config.REVIEW_TIMEOUT)
            except Exception as e:
                print("druga proba padla", t["nr"], e)
                db.quarantine(t["nr"])
        except mailbox.MailPoolEmpty:
            alerts.alert("mail_pool_0", "pula maili wyczerpana")
            await asyncio.sleep(300)
        except PoolExhausted:
            print("pula pusta", t["market"]["cc"])
            db.quarantine(t["nr"], 12)
            await asyncio.sleep(120)
        except Exception as e:
            print("blad", t["nr"], e)
            trup = ("Connection closed" in str(e)
                    or "Target closed" in str(e)
                    or "socket.send" in str(e))
            db.quarantine(t["nr"], 2 if trup else 48)
        finally:
            zajete.discard(t["nr"])
        await asyncio.sleep(random.uniform(*config.SPACING))


async def run():
    logsetup.setup()
    if not (config.PROXY_USER and config.PROXY_PASS):
        print("[proxy] BRAK PROXY_USER/PROXY_PASS w .env - pula padnie")
    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))
    targets = await load()
    db.seed(targets)
    db.prune_leases()
    sprzataj_warm()

    zajete = set()
    ile = max(1, config.MAX_CONCURRENT)
    print("[start] workerow:", ile)
    workery = [asyncio.create_task(worker(pool, targets, zajete))
               for _ in range(ile)]
    licznik = 0
    try:
        while True:
            await asyncio.sleep(60)
            if db.gb_month() >= config.GB_ALARM_GB:
                alerts.alert("gb_limit", "miesieczny limit GB: "
                             + str(round(db.gb_month(), 1)))
            db.prune_outbox()
            sprawdz_maile()
            sprawdz_dysk()
            await potwierdzaj(pool, targets)
            await przygotowuj(pool, targets)
            await dolewaj_warm(pool, targets)
            await przegladaj(pool, targets)
            licznik += 1
            if licznik % 10 == 0:
                sprzataj_warm()
                sprzataj_debug()
    finally:
        for w in workery:
            w.cancel()
        await asyncio.gather(*workery, return_exceptions=True)

if __name__ == "__main__":
    asyncio.run(run())
