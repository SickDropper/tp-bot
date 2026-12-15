# -*- coding: utf-8 -*-
"""Zrzut stanu obslugi maili. Nic nie zmienia."""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)


def linia(t):
    print("\n== " + t)


def wart(nazwa, wartosc):
    print("  %-26s %s" % (nazwa, wartosc))


linia("srodowisko")
env = ROOT / ".env"
if env.exists():
    for l in env.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        s = l.strip()
        if s.split("=")[0].strip() in ("MAIL_PROVIDER", "MAIL_MIX", "MAIL_POOL",
                                       "GMAIL_ACCOUNTS", "MAX_GMAIL_DAY",
                                       "MAIL_PROVIDER "):
            print("  .env:", s)
else:
    print("  .env: BRAK PLIKU")

import config

wart("MAIL_PROVIDER", config.MAIL_PROVIDER)
wart("MAIL_MIX", getattr(config, "MAIL_MIX", "?"))
wart("MAX_GMAIL_DAY", getattr(config, "MAX_GMAIL_DAY", "?"))
wart("MAIL_POOL", getattr(config, "MAIL_POOL", "?"))
wart("GMAIL_ACCOUNTS", getattr(config, "GMAIL_ACCOUNTS", "?"))
for k in ("MAIL_PROVIDER", "MAIL_MIX"):
    if k in os.environ:
        print("  env systemowy:", k, "=", os.environ[k])

linia("xoauth")
try:
    import tools.xoauth as xo
    brak = [n for n in ("STORE", "token", "login", "_load") if not hasattr(xo, n)]
    wart("import", "OK")
    wart("brakujace atrybuty", brak or "brak")
    if hasattr(xo, "STORE"):
        wart("STORE", str(xo.STORE) + " (istnieje: " + str(Path(xo.STORE).exists()) + ")")
except Exception as e:
    wart("import", "PADL " + type(e).__name__ + ": " + str(e)[:120])

linia("pula maili")
pool = Path(getattr(config, "MAIL_POOL", "data/mail_accounts.json"))
wart("plik", str(pool) + " (istnieje: " + str(pool.exists()) + ")")
konta = []
if pool.exists():
    try:
        konta = [a for a in json.loads(pool.read_text(encoding="utf-8-sig")) if isinstance(a, dict)]
    except Exception as e:
        print("  JSON NIE PARSUJE:", type(e).__name__, str(e)[:100])
wart("wpisow", len(konta))
wolne = [a for a in konta if not a.get("used_at") and not a.get("failed_at")]
wart("wolnych", len(wolne))
wart("z flaga oauth", sum(1 for a in wolne if a.get("oauth")))
wart("uzyte (used_at)", sum(1 for a in konta if a.get("used_at")))
wart("spalone (failed_at)", sum(1 for a in konta if a.get("failed_at")))
wart("domeny (top5)", str({}))

linia("tokeny")
try:
    import mailbox as mb
    wart("oauth.json istnieje", Path("data/oauth.json").exists())
    try:
        baza = json.loads(Path("data/oauth.json").read_text("utf-8") or "{}")
        wart("tokenow w pliku", len(baza))
    except Exception as e:
        wart("odczyt oauth.json", type(e).__name__ + ": " + str(e)[:80])
    for a in wolne[:5]:
        print("  _has_token(%s) = %s" % (a.get("email"), mb._has_token(str(a.get("email", "")))))
    linia("symulacja wyboru")
    for zbior in (set(), {"outlook.com"}):
        wyniki = [mb.Mailbox()._pick_kind(zbior) if False else None for _ in range(0)]
        import random
        random.seed(1)
        probka = {}
        for _ in range(30):
            k = mb.Mailbox(proxy=None)._pick_kind(zbior)
            probka[k] = probka.get(k, 0) + 1
        wart("forbidden=" + (str(zbior) if zbior else "brak"), str(probka))
    linia("pozostale funkcje")
    wart("_pool_ma_domene()", mb._pool_ma_domene(set()))
    wart("_pool_ma_domene({outlook.com})", mb._pool_ma_domene({"outlook.com"}))
    wart("pool_left()", mb.pool_left())
    try:
        import db
        wart("provider_today(gmail)", db.provider_today("gmail"))
    except Exception as e:
        wart("provider_today", type(e).__name__)
except Exception as e:
    print("  mailbox: PADL", type(e).__name__, str(e)[:150])

linia("gmail")
g = Path(getattr(config, "GMAIL_ACCOUNTS", "data/gmail_accounts.json"))
wart("plik", str(g) + " (istnieje: " + str(g.exists()) + ")")
if g.exists():
    try:
        wart("wpisow", len(json.loads(g.read_text(encoding="utf-8-sig"))))
    except Exception as e:
        wart("odczyt", type(e).__name__)

linia("wniosek")
if not pool.exists() or not wolne:
    print("  Pula pusta/brak pliku -> bot zawsze wezmie gmail.")
    print("  Naprawa: python -m tools.poolsync")
elif not any(mb._has_token(str(a.get("email", ""))) for a in wolne if a.get("oauth")) \
        and any(a.get("oauth") for a in wolne):
    print("  Konta sa, ale ZADNE nie ma tokenu -> pula jest pomijana, zostaje gmail.")
    print("  Naprawa: python -m tools.oauthvet dostawa.txt 20")
elif config.MAIL_PROVIDER not in ("mix", "pool"):
    print("  MAIL_PROVIDER =", config.MAIL_PROVIDER, "-> pula nieuzywana.")
    print("  Naprawa: MAIL_PROVIDER=mix w .env")
else:
    print("  Pula wyglada uzywalnie - sprawdz probke wyboru powyzej.")
