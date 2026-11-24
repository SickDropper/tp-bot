# -*- coding: utf-8 -*-
import asyncio, json, random
from datetime import datetime

import config, db
from ip_pool import Pool
from orchestrator import RetryNewIdentity, one_review
from providers import Provider
from targets import load

MIN_S, MAX_S = config.SPACING


def ts():
    return datetime.now().strftime("%H:%M:%S")


def zajete():
    """Numery targetów, które już są w kolejce albo poszły."""
    out = set()
    rows = db.conn().execute(
        "SELECT payload FROM outbox WHERE status IN ('queued','sent')").fetchall()
    for r in rows:
        try:
            out.add(int(json.loads(r["payload"])["nr"]))
        except Exception:
            pass
    return out


async def main():
    ile = random.randint(2, 3)
    print(f"[{ts()}] dzis {ile} opinie")

    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))
    targets = sorted(await load(), key=lambda t: t["nr"])
    skip = zajete()
    kolejka = [t for t in targets if t["nr"] not in skip]
    if not kolejka:
        print("brak wolnych targetow")
        return

    zrobione = 0
    for t in kolejka:
        if zrobione >= ile:
            break
        print(f"[{ts()}] start target {t['nr']}: {t['domain']}")
        try:
            await one_review(t, pool)
            zrobione += 1
            print(f"[{ts()}] OK ({zrobione}/{ile})")
        except RetryNewIdentity as e:
            print(f"[{ts()}] retry, target {t['nr']}: {e}")
        except Exception as e:
            print(f"[{ts()}] blad target {t['nr']}: {type(e).__name__}: {e}")

        if zrobione < ile:
            czekaj = random.randint(MIN_S, MAX_S)
            print(f"[{ts()}] nastepna za {czekaj // 60} min")
            await asyncio.sleep(czekaj)

    print(f"[{ts()}] koniec, wystawiono {zrobione}")


if __name__ == "__main__":
    asyncio.run(main())
