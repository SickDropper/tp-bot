# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / "scheduler.py"
s = P.read_text(encoding="utf-8")

if "REVIEW_TIMEOUT" in s:
    raise SystemExit("scheduler.py: juz latany")


def sub(old, new, tag):
    global s
    if old not in s:
        raise SystemExit("BLOK: " + tag)
    s = s.replace(old, new, 1)


sub("import config, db, verify, warmbrowse",
    "import config, db, logsetup, verify, warmbrowse", "import")

sub('''async def run():
    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))''',
    '''async def run():
    logsetup.setup()
    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))''',
    "setup")

sub('''    licznik = 0
    while True:
        if db.posted_today() >= config.MAX_PER_DAY:''',
    '''    licznik = 0
    while True:
        if db.gb_month() >= config.GB_ALARM_GB:
            print("[gb] miesieczny limit", round(db.gb_month(), 1), "GB")
            await asyncio.sleep(1800)
            continue
        db.prune_outbox()
        if db.posted_today() >= config.MAX_PER_DAY:''',
    "petla")

sub('''        try:
            await one_review(t, pool)
        except RetryNewIdentity:
            try:
                await one_review(t, pool)''',
    '''        try:
            await asyncio.wait_for(one_review(t, pool), config.REVIEW_TIMEOUT)
        except asyncio.TimeoutError:
            print("timeout", t["nr"])
            db.quarantine(t["nr"], 6)
        except RetryNewIdentity:
            await asyncio.sleep(120)
            try:
                await asyncio.wait_for(one_review(t, pool), config.REVIEW_TIMEOUT)''',
    "timeout")

sub('''async def potwierdzaj(pool, targets):
    for vq in db.verify_due(2):''',
    '''async def potwierdzaj(pool, targets):
    for vq in db.verify_due(4):''',
    "verify limit")

P.write_text(s, encoding="utf-8")
print("scheduler.py: timeout, ramp w db, alarm GB, czestsze potwierdzanie")
