# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
zmiany = 0


def podmien(path, old, new, tag):
    global zmiany
    p = ROOT / path
    s = p.read_text(encoding="utf-8")
    if old not in s:
        print("  pomijam (brak bloku):", tag)
        return
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    zmiany += 1
    print("  poprawiono:", tag)


podmien("config.py",
        'MAX_CONCURRENT = int(os.getenv("MAX_CONCURRENT", "1"))',
        'MAX_CONCURRENT = int(os.getenv("MAX_CONCURRENT", "2"))', "workerzy domyslnie 2")

P = ROOT / "scheduler.py"
s = P.read_text(encoding="utf-8")

i = s.index("async def run():")
j = s.index('\n\nif __name__ == "__main__":')

NOWE = '''async def worker(pool, targets, zajete):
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
            db.quarantine(t["nr"])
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
            await potwierdzaj(pool, targets)
            await dolewaj_warm(pool, targets)
            await przegladaj(pool, targets)
            licznik += 1
            if licznik % 10 == 0:
                sprzataj_warm()
    finally:
        for w in workery:
            w.cancel()
        await asyncio.gather(*workery, return_exceptions=True)'''

P.write_text(s[:i] + NOWE + s[j:], encoding="utf-8")
zmiany += 1
print("  poprawiono: workery + nadzorca")

podmien(".env.example", "MAX_CONCURRENT=1", "MAX_CONCURRENT=2", "env workery")

print("\nzmian:", zmiany)
