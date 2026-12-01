import asyncio
import os
import random
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import config
import content
import db
from ip_pool import Pool, PoolExhausted
from mailbox import MailPoolEmpty
from orchestrator import RetryNewIdentity, one_review
from providers import Provider
from targets import load

DZIS = 2
LOG_DIR = Path("data/log")
LOCK = Path("data/run.lock")


def ts():
    return datetime.now().strftime("%H:%M:%S")


def log(*a):
    linia = "[" + ts() + "] " + " ".join(str(x) for x in a)
    print(linia)
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        plik = LOG_DIR / ("run-" + datetime.now().strftime("%Y-%m-%d") + ".log")
        with open(plik, "a", encoding="utf-8") as f:
            f.write(linia + "\n")
    except Exception:
        pass


def zajmij():
    if LOCK.exists():
        try:
            pid = int(LOCK.read_text().strip())
            os.kill(pid, 0)
            raise SystemExit("juz dziala, pid " + str(pid) + " (usun data/run.lock jesli to smiec)")
        except (ValueError, OSError):
            pass
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    LOCK.write_text(str(os.getpid()))


def zwolnij():
    try:
        LOCK.unlink()
    except Exception:
        pass


def in_hours(tz):
    try:
        h = datetime.now(ZoneInfo(tz)).hour
    except Exception:
        return True
    return 8 <= h < 21


def przerwa():
    teraz = datetime.now()
    if teraz.hour >= 20:
        cel = (teraz + timedelta(days=1)).replace(hour=8, minute=0, second=0,
                                                  microsecond=0)
    elif teraz.hour < 6:
        cel = teraz.replace(hour=8, minute=0, second=0, microsecond=0)
    else:
        return 3 * 3600
    return max((cel - teraz).total_seconds(), 600)


async def main():
    zajmij()
    targets = await load()
    if not targets:
        log("brak targetow")
        return
    db.seed(targets)
    due = db.due_nrs()
    cele = [t for t in targets if t["nr"] in due]
    log("w kolejce:", len(cele), "| workerow:", config.MAX_CONCURRENT,
        "| limit dnia:", config.MAX_PER_DAY, "| rund:", DZIS)

    licznik = {}
    stan = {"ok": 0, "pad": 0}
    stop = asyncio.Event()
    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))

    async def jeden(t):
        try:
            await one_review(t, pool)
        except RetryNewIdentity:
            await one_review(t, pool)

    async def worker(i, q):
        while not stop.is_set():
            if db.done_today() >= config.MAX_PER_DAY:
                stop.set()
                return
            try:
                t = q.get_nowait()
            except asyncio.QueueEmpty:
                return
            nr = t["nr"]
            if not in_hours(t["market"]["tz"]):
                q.put_nowait(t)
                log("[" + str(i) + "]", "poza godzinami", nr, t["market"]["tz"])
                await asyncio.sleep(600)
                continue
            try:
                await jeden(t)
                db.bump_week(nr, content.quota(t))
                licznik[nr] = licznik.get(nr, 0) + 1
                stan["ok"] += 1
                log("[" + str(i) + "]", "OK", nr, t["domain"],
                    "(" + str(licznik[nr]) + "/" + str(DZIS) + ")")
            except MailPoolEmpty:
                log("pula maili pusta, koncze")
                stop.set()
            except PoolExhausted as e:
                stan["pad"] += 1
                log("[" + str(i) + "]", "pula IP:", e, nr)
                db.quarantine(nr, 6)
            except Exception as e:
                stan["pad"] += 1
                log("[" + str(i) + "]", "PAD", nr, type(e).__name__, str(e)[:150])
                db.quarantine(nr, 6)
            await asyncio.sleep(random.uniform(config.SPACING[0], config.SPACING[1]))

    try:
        for runda in range(1, DZIS + 1):
            if stop.is_set():
                break
            kolejka = [t for t in cele if licznik.get(t["nr"], 0) < runda]
            if not kolejka:
                break
            random.shuffle(kolejka)
            log("runda", runda, ":", len(kolejka), "targetow")
            q = asyncio.Queue()
            for t in kolejka:
                q.put_nowait(t)
            await asyncio.gather(*(worker(i + 1, q) for i in range(config.MAX_CONCURRENT)))
            if runda < DZIS and not stop.is_set():
                p = przerwa()
                log("przerwa", int(p // 60), "min do rundy", runda + 1)
                try:
                    await asyncio.wait_for(stop.wait(), timeout=p)
                except asyncio.TimeoutError:
                    pass
        log("koniec | ok:", stan["ok"], "| pad:", stan["pad"],
            "| dzis w bazie:", db.done_today())
    finally:
        zwolnij()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nprzerwane")
