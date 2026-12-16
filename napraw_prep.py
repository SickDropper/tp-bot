# -*- coding: utf-8 -*-
"""Wprowadza opinie przygotowawcze u obcych biznesow przed opinia u nas.

Uruchom z katalogu glownego repo:  python napraw_prep.py
Podglad bez zmian:                 python napraw_prep.py --dry

Naprawia:
 1. config.py - PREP, PREP_STRICT, MAIN_AFTER_PREP_H, PREP_TRIES_MAX, PREP_PER_CYCLE
 2. .env / .env.example - klucze prepa i obnizony wolumen
 3. db.py - kolumny prep_*, kind w posts, funkcje stanu, liczniki
 4. db.py - assert_fresh zna stan prepped
 5. orchestrator.py - opinia u nas tylko z konta po prepie
 6. scheduler.py - petla przygotowywania kont
 7. nowe pliki: prep.py, prep_content.py, content_prep.json, data/prep.json,
    tools/preptest.py
"""
import py_compile
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DRY = "--dry" in sys.argv
BAK = ".przed-prep.bak"
zmiany, bledy = 0, 0


def podmien(wzg, old, new, tag, ile=1):
    global zmiany, bledy
    p = ROOT / wzg
    if not p.exists():
        print("  BRAK PLIKU:", wzg)
        bledy += 1
        return
    s = p.read_text(encoding="utf-8")
    if new in s:
        print("  pomijam (juz poprawione):", tag)
        return
    if old not in s:
        print("  BLOK NIE ZNALEZIONY:", tag, "->", wzg)
        bledy += 1
        return
    if DRY:
        print("  [dry] podmienilbym:", tag, "->", wzg)
        zmiany += 1
        return
    shutil.copy2(p, p.with_suffix(p.suffix + BAK))
    p.write_text(s.replace(old, new, ile), encoding="utf-8")
    print("  poprawiono:", tag)
    zmiany += 1


def zapisz(wzg, tresc, tag):
    global zmiany
    p = ROOT / wzg
    if p.exists() and p.read_text(encoding="utf-8") == tresc:
        print("  pomijam (juz poprawione):", tag)
        return
    if DRY:
        print("  [dry] nadpisalbym:", tag, "->", wzg)
        zmiany += 1
        return
    if p.exists():
        shutil.copy2(p, p.with_suffix(p.suffix + BAK))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(tresc, encoding="utf-8")
    print("  poprawiono:", tag)
    zmiany += 1


def zapisz_nowy(wzg, tresc, tag):
    global zmiany
    p = ROOT / wzg
    if p.exists():
        print("  pomijam (plik istnieje):", tag)
        return
    if DRY:
        print("  [dry] utworzylbym:", tag, "->", wzg)
        zmiany += 1
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(tresc, encoding="utf-8")
    print("  utworzono:", tag)
    zmiany += 1


def env_klucz(wzg, klucz, wartosc):
    global zmiany
    p = ROOT / wzg
    if not p.exists():
        return
    s = p.read_text(encoding="utf-8-sig", errors="replace")
    linie = s.splitlines()
    for i, l in enumerate(linie):
        if l.strip().startswith(klucz + "="):
            if l.strip() == klucz + "=" + wartosc:
                return
            linie[i] = klucz + "=" + wartosc
            break
    else:
        linie.append(klucz + "=" + wartosc)
    if DRY:
        print("  [dry] ustawilbym", klucz + "=" + wartosc, "w", wzg)
        zmiany += 1
        return
    shutil.copy2(p, p.with_suffix(p.suffix + BAK))
    p.write_text("\n".join(linie) + "\n", encoding="utf-8")
    print("  poprawiono:", klucz, "w", wzg)
    zmiany += 1


# ---------------------------------------------------------------- 1. config.py
STARY_H = 'HOUR_SPREAD = int(os.getenv("HOUR_SPREAD", "1"))'
NOWY_H = STARY_H + """
PREP = os.getenv("PREP", "1") == "1"
PREP_STRICT = os.getenv("PREP_STRICT", "1") == "1"
MAIN_AFTER_PREP_H = (float(os.getenv("MAIN_AFTER_PREP_MIN", "12")),
                     float(os.getenv("MAIN_AFTER_PREP_MAX", "48")))
PREP_TRIES_MAX = int(os.getenv("PREP_TRIES_MAX", "3"))
PREP_PER_CYCLE = int(os.getenv("PREP_PER_CYCLE", "2"))
PREP_BANK = _abs("content_prep.json")
PREP_TARGETS = _abs("data/prep.json")
"""

# ------------------------------------------------------------------- 3. db.py
STARA_MIGR = '    _add_col(c, "identities", "mail_pw", "TEXT")'
NOWA_MIGR = STARA_MIGR + """
    _add_col(c, "identities", "prep_count", "INTEGER DEFAULT 0")
    _add_col(c, "identities", "prep_at", "TEXT")
    _add_col(c, "identities", "prep_tries", "INTEGER DEFAULT 0")
    _add_col(c, "posts", "kind", "TEXT DEFAULT 'main'")"""

STARY_POSTED = '''def posted_today():
    start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return conn().execute("SELECT COUNT(*) c FROM posts WHERE at>=?",
                          (start.isoformat(),)).fetchone()["c"]'''

NOWY_POSTED = '''def posted_today():
    start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return conn().execute("SELECT COUNT(*) c FROM posts WHERE at>=?"
                          " AND COALESCE(kind,'main')='main'",
                          (start.isoformat(),)).fetchone()["c"]'''

STARA_FRESH = '''            " WHERE target_nr=? AND state IN ('warm','used')", (nr,)):'''
NOWA_FRESH = '''            " WHERE target_nr=? AND state IN ('warm','prepped','used')", (nr,)):'''

STARY_WARM_DROP = '''def prune_warm(keep_days=10):'''
NOWY_WARM_DROP = '''def prep_ready(limit=1):
    """Konta po rejestracji, ktore czekaja na opinie przygotowawcza."""
    return conn().execute(
        "SELECT * FROM identities WHERE state='warm' AND ready_at<=?"
        " AND COALESCE(prep_count,0)=0 ORDER BY ready_at LIMIT ?",
        (now(), limit)).fetchall()


def prep_pending(cc):
    return conn().execute(
        "SELECT COUNT(*) c FROM identities WHERE state='warm' AND cc=?"
        " AND COALESCE(prep_count,0)=0", (cc,)).fetchone()["c"]


def prep_done(ident_id, godz):
    ready = (datetime.now(timezone.utc) + timedelta(hours=godz)).isoformat()
    conn().execute("UPDATE identities SET state='prepped',"
                   " prep_count=COALESCE(prep_count,0)+1, prep_at=?, ready_at=?,"
                   " prep_tries=0 WHERE id=?", (now(), ready, ident_id))
    conn().commit()


def prep_delay(ident_id, godz):
    ready = (datetime.now(timezone.utc) + timedelta(hours=godz)).isoformat()
    conn().execute("UPDATE identities SET ready_at=?,"
                   " prep_tries=COALESCE(prep_tries,0)+1 WHERE id=?",
                   (ready, ident_id))
    conn().commit()


def prepped_ready(cc):
    return conn().execute(
        "SELECT * FROM identities WHERE state='prepped' AND cc=? AND ready_at<=?"
        " ORDER BY ready_at LIMIT 1", (cc, now())).fetchone()


def note_prep(ident, domena, body, url):
    cur = conn().execute(
        "INSERT INTO posts(nr,h,stars,url,at,check_at,identity_id,kind)"
        " VALUES(0,?,?,?,?,?,?,'prep')",
        (body.get("h") or "", body.get("stars"), url, now(), now(),
         ident["id"]))
    conn().commit()
    return cur.lastrowid


def prune_warm(keep_days=10):'''

# ----------------------------------------------------------- 5. orchestrator.py
STARY_ONE = '''    if config.WARM:
        row = db.warm_ready(target["market"]["cc"])
        if row is None and target["market_key"] == "BE":
            row = db.warm_ready(MARKETS["BE_NL"]["cc"])
        if row is not None:'''

NOWY_ONE = '''    if config.WARM:
        row = db.prepped_ready(target["market"]["cc"])
        if row is None and target["market_key"] == "BE":
            row = db.prepped_ready(MARKETS["BE_NL"]["cc"])
        if row is None and config.PREP_STRICT:
            return None
        if row is not None:'''

# -------------------------------------------------------------- 6. scheduler.py
STARY_IMP = 'import alerts, config, db, logsetup, mailbox, verify, warmbrowse'
NOWY_IMP = 'import alerts, config, db, logsetup, mailbox, prep, verify, warmbrowse'

STARY_DOLEWAJ = 'async def dolewaj_warm(pool, targets):'
NOWY_DOLEWAJ = '''async def przygotowuj(pool, targets):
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


async def dolewaj_warm(pool, targets):'''

STARY_LOOP = '''            await potwierdzaj(pool, targets)
            await dolewaj_warm(pool, targets)'''
NOWY_LOOP = '''            await potwierdzaj(pool, targets)
            await przygotowuj(pool, targets)
            await dolewaj_warm(pool, targets)'''

# -------------------------------------------------------------- 7. nowe pliki
PREP_PY = '''# -*- coding: utf-8 -*-
"""Opinia przygotowawcza u obcego biznesu, zeby konto mialo historie."""
import random

import browser, config, db, identity, prep_content
from ip_pool import IpDrift


def _cel(wpis, market):
    d = wpis["domain"]
    return {"nr": 0, "domain": d,
            "evaluate": "https://www.trustpilot.com/evaluate/" + d,
            "profile": wpis.get("profile")
            or "https://www.trustpilot.com/review/" + d,
            "market": market, "market_key": ""}


def _wybierz(market, target):
    bank = prep_content.bank()
    klucz = (market.get("lang") or "").lower()
    lista = bank.get(klucz) or bank.get("default") or []
    lista = [p for p in lista
             if p.get("domain") and p["domain"] != target.get("domain")]
    if not lista:
        raise RuntimeError("brak celow prep dla jezyka " + klucz)
    return random.choice(lista)


async def run_one(row, market, pool, target):
    ident = identity.restore(row, market)
    forbidden = {r["asn"] for r in db.last_identities(row["target_nr"], 5)}
    lease = await pool.acquire(ident["cc"], ident["id"], forbidden, ())
    ident["ip"] = lease.ip
    ctx = None
    try:
        cel = _cel(_wybierz(market, target), market)
        body = prep_content.pick(market.get("lang"))
        ctx = await browser.launch(ident, lease)
        page = ctx.pages[0]
        await browser.open_evaluate(page, cel)
        await browser.assert_target(page, cel)
        await browser.fill_review(page, body["stars"], body, body["days_back"],
                                  False)
        await lease.confirm()
        if config.DRYRUN:
            db.prep_delay(ident["id"], 1)
            return None
        url = await browser.submit(page)
        db.note_prep(ident, cel["domain"], body, url)
        db.prep_done(ident["id"], random.uniform(*config.MAIN_AFTER_PREP_H))
        print("   [prep] historia u", cel["domain"], "->", ident["email"])
        return url
    except (IpDrift, browser.Captcha):
        db.prep_delay(ident["id"], 6)
        raise
    except Exception as e:
        if (row["prep_tries"] or 0) + 1 >= config.PREP_TRIES_MAX:
            db.warm_drop(ident["id"], "dead")
            print("   [prep] konto padlo po probach", ident["email"], str(e)[:90])
        else:
            db.prep_delay(ident["id"], 12)
        raise
    finally:
        if ctx:
            try:
                await ctx.close()
            except Exception:
                pass
            try:
                browser.trim(config.PROFILE_DIR + "/" + ident["id"])
            except Exception:
                pass
        try:
            await pool.burn(lease)
        except Exception:
            pass
'''

PREP_CONTENT = '''# -*- coding: utf-8 -*-
"""Krotkie teksty na opinie przygotowawcze. Bank per jezyk."""
import json
import random
from collections import deque

import config

_BANK = None
_OST = {}


def _load():
    global _BANK
    if _BANK is None:
        with open(config.PREP_BANK, encoding="utf-8") as f:
            _BANK = json.load(f)
    return _BANK


def bank():
    try:
        return _load()
    except Exception:
        return {}


def pick(lang, rnd=None):
    rnd = rnd or random
    klucz = (lang or "").lower()
    b = _load()
    pula = b.get(klucz) or b.get("default") or []
    if not pula:
        raise RuntimeError("brak tekstow prep dla jezyka " + klucz)
    ost = _OST.setdefault(klucz, deque(maxlen=6))
    swieze = [c for c in pula if c["text"] not in ost] or pula
    c = dict(rnd.choice(swieze))
    ost.append(c["text"])
    c["stars"] = rnd.choices([5, 4], weights=[80, 20])[0]
    c["days_back"] = rnd.randint(1, 7)
    c["incentivized"] = False
    c["h"] = ""
    return c
'''

PREP_JSON = '''{
  "pl": [{"domain": "zalando.pl"}, {"domain": "mediaexpert.pl"},
         {"domain": "sferis.pl"}, {"domain": "empik.com"}],
  "de": [{"domain": "zalando.de"}, {"domain": "otto.de"},
         {"domain": "notebooksbilliger.de"}],
  "at": [{"domain": "zalando.at"}, {"domain": "mediamarkt.at"}],
  "nl": [{"domain": "zalando.nl"}, {"domain": "bol.com"},
         {"domain": "coolblue.nl"}],
  "fr": [{"domain": "zalando.fr"}, {"domain": "cdiscount.com"}],
  "gb": [{"domain": "zalando.co.uk"}, {"domain": "argos.co.uk"},
         {"domain": "currys.co.uk"}],
  "es": [{"domain": "zalando.es"}, {"domain": "mediamarkt.es"}],
  "it": [{"domain": "zalando.it"}, {"domain": "unieuro.it"}],
  "cz": [{"domain": "zalando.cz"}, {"domain": "alza.cz"}],
  "sv": [{"domain": "zalando.se"}, {"domain": "cdon.se"}],
  "pt": [{"domain": "zalando.pt"}, {"domain": "worten.pt"}],
  "default": [{"domain": "zalando.com"}, {"domain": "temu.com"},
              {"domain": "booking.com"}]
}
'''

PREP_BANK = '''{
  "pl": [
    {"title": "Szybka dostawa i zgodny rozmiar", "text": "Zamowienie przyszlo szybciej niz w zapowiedziach, paczka dobrze zabezpieczona, rozmiar zgodny z tabela."},
    {"title": "Zwrot bez problemu", "text": "Zwrot poszedl bez problemu, pieniadze wrocily w kilka dni, obsluga odpisala tego samego dnia."},
    {"title": "Duzy wybor sensowne ceny", "text": "Duzy wybor i sensowne ceny, aplikacja dziala plynnie, kupuje regularnie od dwoch lat."},
    {"title": "Dostawa w oknie czasowym", "text": "Kurier przyjechal w wyznaczonym oknie, wszystko w porzadku, nie mam do czego sie przyczepic."},
    {"title": "Rozmiarowka normalna", "text": "Rozmiarowka normalna, material przyjemny, po praniu nic sie nie stalo."},
    {"title": "Lepiej niz sie spodziewalem", "text": "Kupilem w promocji, przyszlo w dwa dni, jakosc lepsza niz sie spodziewalem za te pieniadze."},
    {"title": "Wszystko sprawnie od poczatku", "text": "Konto zalozone bez problemu, potem zwrot i ponowne zamowienie, wszystko sprawnie."},
    {"title": "Szybka reakcja obslugi", "text": "Obsluga klienta odpisala w ciagu godziny i rozwiazala sprawe bez przepychanek."},
    {"title": "Solidne pakowanie i tracking", "text": "Paczka zapakowana szczelnie, nic sie nie pogniotlo, kod sledzenia dzialal na biezaco."},
    {"title": "Nigdy nie bylo wpadki", "text": "Zamawiam tu od jakiegos czasu i nigdy nie bylo wpadki, ceny w porzadku."},
    {"title": "Zwrot przez aplikacje", "text": "Zwrot zrobiony przez apke w dwie minuty, etykieta od razu, zero dzwonienia."},
    {"title": "Zgodne z opisem", "text": "Towar zgodny z opisem, faktura na firme bez pytan, dostawa nastepnego dnia."}
  ],
  "de": [
    {"title": "Schnelle Lieferung passt", "text": "Bestellung kam schneller als angekuendigt, gut verpackt, Groesse passt."},
    {"title": "Ruecksendung unkompliziert", "text": "Ruecksendung war unkompliziert, Geld war nach drei Tagen zurueck."},
    {"title": "Grosse Auswahl faire Preise", "text": "Grosse Auswahl und faire Preise, App laeuft fluessig."},
    {"title": "Lieferung im Zeitfenster", "text": "Lieferung im angegebenen Zeitfenster, alles in Ordnung."},
    {"title": "Besser als erwartet", "text": "Qualitaet besser als erwartet, gerne wieder."},
    {"title": "Schneller Support", "text": "Support hat am selben Tag geantwortet und das Problem geloest."},
    {"title": "Sorgfaeltig verpackt", "text": "Sorgfaeltig verpackt, Sendungsverfolgung lief durchgehend."},
    {"title": "Seit Monaten keine Probleme", "text": "Bestelle seit Monaten, nie Probleme gehabt."},
    {"title": "Retoure in zwei Minuten", "text": "Retoure in zwei Minuten erledigt, Label sofort da."},
    {"title": "Ware wie beschrieben", "text": "Ware wie beschrieben, Rechnung ohne Rueckfragen."}
  ],
  "nl": [
    {"title": "Snelle levering", "text": "Bestelling sneller binnen dan beloofd, goed verpakt, maat klopt."},
    {"title": "Retour zo geregeld", "text": "Retour was zo geregeld, geld binnen drie dagen terug."},
    {"title": "Groot aanbod nette prijzen", "text": "Groot aanbod en nette prijzen, app werkt soepel."},
    {"title": "Binnen het tijdvak", "text": "Levering binnen het tijdvak, alles prima."},
    {"title": "Beter dan verwacht", "text": "Kwaliteit beter dan verwacht, kom hier vaker."},
    {"title": "Snelle klantenservice", "text": "Klantenservice reageerde dezelfde dag."},
    {"title": "Zorgvuldig verpakt", "text": "Zorgvuldig verpakt en track en trace werkte."},
    {"title": "Nooit problemen", "text": "Bestel hier al maanden, nooit problemen."}
  ],
  "fr": [
    {"title": "Livraison rapide", "text": "Commande arrivee plus vite que prevu, bien emballee, taille correcte."},
    {"title": "Retour simple", "text": "Retour simple, remboursement en trois jours."},
    {"title": "Grand choix prix corrects", "text": "Grand choix et prix corrects, l application est fluide."},
    {"title": "Dans le creneau annonce", "text": "Livraison dans le creneau annonce, tout va bien."},
    {"title": "Meilleur que prevu", "text": "Qualite meilleure que prevu, je reviendrai."},
    {"title": "Service reactif", "text": "Le service client a repondu le jour meme."},
    {"title": "Emballage soigne", "text": "Emballage soigne et suivi a jour."},
    {"title": "Jamais de souci", "text": "Je commande depuis des mois, jamais de souci."}
  ],
  "default": [
    {"title": "Arrived earlier than promised", "text": "Order arrived earlier than promised, well packed, size fits."},
    {"title": "Return was easy", "text": "Return was easy, refund landed in three days."},
    {"title": "Big choice fair prices", "text": "Big choice and fair prices, app runs smooth."},
    {"title": "Inside the time slot", "text": "Delivered inside the time slot, no complaints."},
    {"title": "Better than expected", "text": "Quality better than expected, will order again."},
    {"title": "Support replied same day", "text": "Support replied the same day and sorted it."},
    {"title": "Carefully packed", "text": "Carefully packed, tracking updated all the way."},
    {"title": "Never an issue", "text": "Been ordering for months, never an issue."},
    {"title": "Refund in two minutes", "text": "Refund processed in two minutes through the app."},
    {"title": "Item as described", "text": "Item as described, invoice without questions."}
  ]
}
'''

PREPTEST = '''# -*- coding: utf-8 -*-
"""Reczne uruchomienie jednej opinii przygotowawczej.

python -m tools.preptest
python -m tools.preptest --nr 1
python -m tools.preptest --id <id konta>
"""
import argparse
import asyncio

import config, db, prep
from ip_pool import Pool
from providers import Provider
from targets import load


def _rozdanie():
    for r in db.conn().execute(
            "SELECT target_nr, COUNT(*) n FROM identities WHERE state='warm'"
            " AND COALESCE(prep_count,0)=0 GROUP BY target_nr ORDER BY target_nr"):
        print("   target", r["target_nr"], "->", r["n"], "konta")


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nr", type=int)
    ap.add_argument("--id")
    a = ap.parse_args()

    if a.id:
        row = db.conn().execute("SELECT * FROM identities WHERE id=?",
                                (a.id,)).fetchone()
        rows = [row] if row else []
    elif a.nr:
        rows = db.conn().execute(
            "SELECT * FROM identities WHERE state='warm' AND target_nr=?"
            " AND COALESCE(prep_count,0)=0 ORDER BY ready_at", (a.nr,)).fetchall()
    else:
        rows = db.prep_ready(8)

    if not rows:
        print("brak konta gotowego do prepa"
              + (" dla targetu " + str(a.nr) if a.nr else ""))
        print("stan puli warm:")
        _rozdanie()
        raise SystemExit(1)

    targets = await load()
    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))
    for row in rows:
        t = next((x for x in targets if x["nr"] == row["target_nr"]), None)
        if not t:
            print("brak targetu", row["target_nr"], "w arkuszu - pomijam")
            continue
        print("prep dla", row["email"], "| target", t["nr"], "|", t["domain"])
        try:
            print("OK", await prep.run_one(row, t["market"], pool, t))
        except Exception as e:
            print("PADL", type(e).__name__, str(e)[:160])
        return


if __name__ == "__main__":
    asyncio.run(main())
'''

PLIKI = ("config.py", "db.py", "orchestrator.py", "scheduler.py", "prep.py",
         "prep_content.py", "tools/preptest.py")


def main():
    if not (ROOT / "scheduler.py").exists():
        raise SystemExit("uruchom z katalogu glownego repo")

    print("1) config.py - prep")
    podmien("config.py", STARY_H, NOWY_H, "klucze prep")

    print("2) .env / .env.example - prep i wolumen")
    for plik in (".env", ".env.example"):
        env_klucz(plik, "PREP", "1")
        env_klucz(plik, "PREP_STRICT", "1")
        env_klucz(plik, "MAIN_AFTER_PREP_MIN", "12")
        env_klucz(plik, "MAIN_AFTER_PREP_MAX", "48")
        env_klucz(plik, "PREP_TRIES_MAX", "3")
        env_klucz(plik, "PREP_PER_CYCLE", "2")
        env_klucz(plik, "MAX_GMAIL_DAY", "8")
        env_klucz(plik, "MAX_PER_ACCOUNT_DAY", "1")
        env_klucz(plik, "PER_WEEK", "10")

    print("3) db.py - stan prepped, liczniki, kind")
    podmien("db.py", STARA_MIGR, NOWA_MIGR, "kolumny prep i kind")
    podmien("db.py", STARY_POSTED, NOWY_POSTED, "posted_today tylko main")
    podmien("db.py", STARA_FRESH, NOWA_FRESH, "assert_fresh prepped")
    podmien("db.py", STARY_WARM_DROP, NOWY_WARM_DROP, "funkcje prep")

    print("4) orchestrator.py - opinia u nas tylko po prepie")
    podmien("orchestrator.py", STARY_ONE, NOWY_ONE, "prepped_ready")

    print("5) scheduler.py - petla przygotowywania")
    podmien("scheduler.py", STARY_IMP, NOWY_IMP, "import prep")
    podmien("scheduler.py", STARY_DOLEWAJ, NOWY_DOLEWAJ, "przygotowuj")
    podmien("scheduler.py", STARY_LOOP, NOWY_LOOP, "wywolanie w petli")

    print("6) nowe pliki")
    zapisz("prep.py", PREP_PY, "modul prep")
    zapisz("prep_content.py", PREP_CONTENT, "modul tekstow prep")
    zapisz("content_prep.json", PREP_BANK, "bank tekstow prep")
    zapisz_nowy("data/prep.json", PREP_JSON, "cele przygotowawcze")
    zapisz("tools/preptest.py", PREPTEST, "narzedzie preptest")

    print("\nzmian:", zmiany, "| bledow:", bledy)
    if DRY:
        print("tryb --dry, nic nie zapisano")
        return
    if bledy:
        print("UWAGA: czesc blokow nie znaleziona - sprawdz pliki recznie.")
    sprawdz()


def sprawdz():
    print("\n--- kontrola ---")
    for plik in PLIKI:
        try:
            py_compile.compile(str(ROOT / plik), doraise=True)
            print(plik + ": skladnia OK")
        except Exception as e:
            print(plik + ": BLAD SKLADNI " + str(e)[:140])
    try:
        import config
        print("config: PREP =", config.PREP, "| PREP_STRICT =", config.PREP_STRICT,
              "| MAIN_AFTER_PREP_H =", config.MAIN_AFTER_PREP_H,
              "| PER_WEEK =", config.PER_WEEK)
    except Exception as e:
        print("config: import padl", type(e).__name__, str(e)[:120])
    try:
        import db
        for n in ("prep_ready", "prep_done", "prep_delay", "prepped_ready",
                  "note_prep"):
            if not hasattr(db, n):
                print("db: BRAK", n)
                break
        else:
            print("db: funkcje sa")
        print("konta gotowe do prepa:", len(db.prep_ready(50)),
              "| po prepie:", sum(1 for _ in db.conn().execute(
                  "SELECT 1 FROM identities WHERE state='prepped'")))
    except Exception as e:
        print("db: import padl", type(e).__name__, str(e)[:120])
    try:
        import prep_content
        b = prep_content.bank()
        print("teksty prep:", {k: len(v) for k, v in b.items()})
    except Exception as e:
        print("prep_content: import padl", type(e).__name__, str(e)[:120])
    print("\nDalej: python -m tools.preptest")
    print("Potem: python -m tools.dryrun --nr 1")


if __name__ == "__main__":
    main()
