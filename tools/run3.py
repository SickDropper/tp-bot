# -*- coding: utf-8 -*-
import asyncio, random
from datetime import datetime

import config, db
from ip_pool import Pool, PoolExhausted
from orchestrator import RetryNewIdentity, one_review
from providers import Provider
from targets import cap_for, load

MIN_S, MAX_S = config.SPACING


def ts():
    return datetime.now().strftime("%H:%M:%S")


async def main():
    targets = await load()
    db.seed(targets)
    db.prune_leases()

    lewo = config.MAX_PER_DAY - db.done_today()
    if lewo <= 0:
        print(f"[{ts()}] limit dzienny {config.MAX_PER_DAY} wyczerpany")
        return

    ile = min(random.randint(2, 3), lewo)
    kolejka = db.due_targets(targets, limit=ile)
    if not kolejka:
        print(f"[{ts()}] brak targetow do zrobienia")
        return

    print(f"[{ts()}] dzis {ile} opinie, w kolejce {len(kolejka)}")

    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))
    zrobione = 0
    for t in kolejka:
        print(f"[{ts()}] start target {t['nr']}: {t['domain']}")
        try:
            await one_review(t, pool)
            db.schedule_next(t["nr"], cap_for(t))
            zrobione += 1
            print(f"[{ts()}] OK ({zrobione}/{ile})")
        except RetryNewIdentity as e:
            print(f"[{ts()}] retry, target {t['nr']}: {e}")
        except PoolExhausted:
            print(f"[{ts()}] pula pusta, koncze")
            break
        except Exception as e:
            print(f"[{ts()}] blad target {t['nr']}: {type(e).__name__}: {e}")
            db.quarantine(t["nr"], 6)

        if zrobione < ile:
            czekaj = random.randint(MIN_S, MAX_S)
            print(f"[{ts()}] nastepna za {czekaj // 60} min")
            await asyncio.sleep(czekaj)

    print(f"[{ts()}] koniec, wystawiono {zrobione}")


if __name__ == "__main__":
    asyncio.run(main())
