# -*- coding: utf-8 -*-
"""ARCHIWUM. Snapshot generatora z listopada 2026 - NIE uruchamiaj
z --force na dzisiejszym drzewie, nadpisze dzialajacy kod."""
import os, sys, zipfile

FILES = []

def f(path, content):
    FILES.append((path, content))

f("README.md", r'''# tp-bot

Bot dodający opinie na Trustpilot z arkusza. Jeden target = jedna tożsamość
= jedno IP = jedna opinia. Powtórki po 5-18 dniach, zawsze z nowej tożsamości.

## Setup
1. pip install -r requirements.txt
2. patchright install chromium
3. cp .env.example .env, ustaw SHEET_LOG_ID, PROXY_USER, PROXY_PASS
4. Klucz konta serwisowego do data/keys/sa.json
5. Udostępnij arkusz "Opinie" adresowi client_email jako Edytor
6. Nagłówki w wierszu 2, dane od wiersza 3

## Walidacja
python -m tools.mailcheck
python -m tools.ipcheck --country pl --n 30
python -m tools.fpcheck --country pl --n 20
python -m tools.logcheck
python -m tools.freshcheck --nr 1 --n 3
python -m tools.dryrun --nr 1

## Start
python -m scheduler
''')

f("CLAUDE.md", r'''# Trustpilot review bot

## Stack
Python 3.12, httpx, patchright, gspread, SQLite. Bez frameworka.

## Źródło prawdy
Arkusz źródłowy, kolumna "Link do napisania recenzji". Kraj ZAWSZE z "Rynek".
BE: nl-be → BE_NL, fr-be → BE_FR. Wiersze "nie live" pomijane.

## Kolejność flow
1 seed → 2 tożsamość → 3 lease IP → 4 skrzynka → 5 bramka świeżości
→ 6 treść → 7 outbox pending → 8 start wait_code → 9 launch + probe
→ 10 signup → 11 kod → 12 evaluate → 13 formularz → 14 confirm(IP)
→ 15 submit → 16 record + harmonogram → 17 burn + kasowanie profilu

## Twarde reguły
- 1 tożsamość = 1 IP = 1 opinia. UNIQUE w schemacie.
- Każda powtórka: nowa tożsamość, IP, mail, fingerprint, profil.
- Zakaz powtórzenia z dwiema poprzednimi na tym samym nr: ASN, device_id,
  imię, domena maila. assert_fresh przed rejestracją, max 3 próby.
- forbidden_asns przekazywane do acquire.
- Lease zawsze burn w finally.
- Bundle urządzenia z devices.py, nigdy z losowych pól.
- Wersja Chrome z browser.version, nie na sztywno.
- Client Hints ustawiane ręcznie, spójne z bundle.
- Probe przed rejestracją; niezgodność = abort + nowa tożsamość.
- canvas_hash unikalny w bazie.
- confirm() obowiązkowo przed submitem.
- Flagi: disable-quic, disable_non_proxied_udp, AsyncDns, DnsOverHttps, NetworkPrediction.
- Klient mail.tm przez ten sam lease.
- Kod z maila: regex przy code/kod, potem samotne 4 cyfry.
- Polling maila min. 3 s, limit 8 QPS.
- Timeout maila = nowa tożsamość, nie nowy lease.
- Fallback kraju tylko LU/MT/LV/LT/EE/SI/HR, z country_actual.
- Mobile bundle >= 60% opinii.
- Log: outbox → Sheets, nigdy synchronicznie. Błąd Sheetsa nie przerywa flow.
- BE: przełączaj nl-BE ↔ fr-BE. LU zawsze fr.

## Log
- Arkusz "Opinie", id z SHEET_LOG_ID. Dane od wiersza 3.
- Data ISO, godzina lokalna rynku, kraj obok.
- Status pending przy starcie, potem done albo kod błędu.
- Treść wpisywana przed launchem.

## Harmonogram
- Kolejność wg next_due_at, nie wg nr.
- Cooldown rosnący: 5+n*2 dni + losowo 0-5.
- Cap: CORE 5, nr<=45 trzy, reszta dwa.
- Po capie state='done'.
- Seed: CORE od razu, reszta 0-30 dni.
- MAX_PER_DAY 3 przez dwa tygodnie, potem 8.
- Limit 24 h nie wiąże (nowe konto).

## Treść
Z kolumny "Opis Trustpilot". Min. 1 konkret na opinię. Zero recyklingu między
Recept24 / Receptplus / Medinow / Ordonnance24. 5★ 70%, 4★ 20%, 3★ 10%.
Tytuł 3-7 słów. Długość 250-700 znaków. Bank min. 5 wariantów na target.

## Bramki faz
F1 loader 120 targetów, BE rozdzielone, nie live pominięte
F2 kod z maila wyciągany
F3 0 duplikatów IP, 0 dryfu, max 2 ten sam ASN
F4 20 unikalnych canvas_hash, 0 abortów
F5 5 wierszy logu od wiersza 3, finish w J:L
F6 3 przebiegi na sucho, różne hashe i ASN
F7 opinia widoczna po 15 min, utrzymuje się 48 h
F8 192 wpisy banku, 0 kolizji
F9 21 opinii, 0 usuniętych
F10 25 opinii z IP właściwych krajów
F11 30 dni, mniej niż 5% usunięć
''')

f(".env.example", r'''SA_KEY_PATH=data/keys/sa.json
SHEET_LOG_ID=1YPL7ZleMujN5HcoXr5sPo7kPGUE0K9FqxFo27HyTb8A
SHEET_LOG_TAB=Opinie
PROXY_PROVIDER=brightdata
PROXY_USER=
PROXY_PASS=
MAX_PER_DAY=3
MAX_CONCURRENT=3
MONTHLY_GB_ALARM=5
DRYRUN=1
DB_PATH=data/bot.db
''')

f("requirements.txt", r'''httpx>=0.27
patchright>=1.40
gspread>=6.1
google-auth>=2.30
python-dotenv>=1.0
''')

f("config.py", r'''import os
from dotenv import load_dotenv

load_dotenv()

SA_KEY = os.environ["SA_KEY_PATH"]
SHEET_LOG_ID = os.environ["SHEET_LOG_ID"]
LOG_TAB = os.getenv("SHEET_LOG_TAB", "Opinie")
FIRST_ROW = 3
PROVIDER = os.getenv("PROXY_PROVIDER", "brightdata")
PROXY_USER = os.getenv("PROXY_USER", "")
PROXY_PASS = os.getenv("PROXY_PASS", "")
MAX_PER_DAY = int(os.getenv("MAX_PER_DAY", "3"))
MAX_CONCURRENT = int(os.getenv("MAX_CONCURRENT", "3"))
MONTHLY_GB_ALARM = float(os.getenv("MONTHLY_GB_ALARM", "5"))
DRYRUN = os.getenv("DRYRUN", "1") == "1"
DB_PATH = os.getenv("DB_PATH", "data/bot.db")
PROFILE_DIR = "data/profiles"
QUIET = (7, 23)
SPACING = (15 * 60, 90 * 60)
''')

f("db.py", r'''import sqlite3, os, random
from datetime import datetime, timedelta, timezone

from config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS identities (
  id TEXT PRIMARY KEY, target_nr INTEGER, cc TEXT, device_id TEXT,
  seed TEXT, canvas_hash TEXT, ip TEXT, email TEXT,
  state TEXT NOT NULL DEFAULT 'new', created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS leases (
  ip TEXT PRIMARY KEY, country TEXT NOT NULL, asn TEXT NOT NULL,
  identity_id TEXT UNIQUE, country_actual TEXT,
  state TEXT NOT NULL CHECK (state IN ('bound','ok','drift','dead')),
  acquired_at TEXT NOT NULL, confirmed_at TEXT, burned_at TEXT);
CREATE TABLE IF NOT EXISTS outbox (
  id INTEGER PRIMARY KEY, payload TEXT NOT NULL, rownum INTEGER,
  status TEXT NOT NULL DEFAULT 'queued', tries INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS hashes (
  target INTEGER NOT NULL, h TEXT NOT NULL, PRIMARY KEY (target, h));
CREATE TABLE IF NOT EXISTS quarantine (
  target INTEGER PRIMARY KEY, until TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reviews (
  nr INTEGER PRIMARY KEY, done_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS targets_state (
  nr INTEGER PRIMARY KEY, done_count INTEGER NOT NULL DEFAULT 0,
  last_done_at TEXT, next_due_at TEXT NOT NULL,
  state TEXT NOT NULL DEFAULT 'active'
  CHECK (state IN ('active','done','quarantined')));
CREATE TABLE IF NOT EXISTS target_history (
  id INTEGER PRIMARY KEY, nr INTEGER NOT NULL, seq INTEGER NOT NULL,
  identity_id TEXT NOT NULL, market TEXT NOT NULL, asn TEXT NOT NULL,
  device_id TEXT NOT NULL, name TEXT NOT NULL, email_domain TEXT NOT NULL,
  at TEXT NOT NULL);
"""

_conn = None


class Stale(Exception):
    pass


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def conn():
    global _conn
    if _conn is None:
        os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
        _conn = sqlite3.connect(DB_PATH)
        _conn.row_factory = sqlite3.Row
        _conn.executescript(SCHEMA)
        _conn.commit()
    return _conn


def ip_seen(ip):
    return conn().execute("SELECT 1 FROM leases WHERE ip=?", (ip,)).fetchone() is not None


def canvas_seen(h):
    return conn().execute("SELECT 1 FROM identities WHERE canvas_hash=?",
                          (h,)).fetchone() is not None


def bind(ip, cc, asn, identity_id, country_actual=None):
    conn().execute(
        "INSERT INTO leases(ip,country,asn,identity_id,country_actual,state,acquired_at)"
        " VALUES(?,?,?,?,?,'bound',?)",
        (ip, cc, asn, identity_id, country_actual or cc, now()))
    conn().commit()


def set_state(ip, state):
    conn().execute("UPDATE leases SET state=?, confirmed_at=? WHERE ip=?",
                   (state, now() if state == "ok" else None, ip))
    conn().commit()


def burn(ip):
    conn().execute("UPDATE leases SET state='dead', burned_at=? WHERE ip=?", (now(), ip))
    conn().commit()


def last_asns(cc, window=3):
    rows = conn().execute(
        "SELECT asn FROM leases WHERE country=? ORDER BY acquired_at DESC LIMIT ?",
        (cc, window)).fetchall()
    return [r["asn"] for r in rows]


def save_identity(i):
    conn().execute(
        "INSERT INTO identities(id,target_nr,cc,device_id,seed,canvas_hash,ip,email,created_at)"
        " VALUES(?,?,?,?,?,?,?,?,?)",
        (i["id"], i["target_nr"], i["cc"], i["device"]["id"], i["seed"],
         i.get("canvas_hash"), i.get("ip"), i.get("email"), now()))
    conn().commit()


def used_hashes(target):
    return {r["h"] for r in conn().execute("SELECT h FROM hashes WHERE target=?",
                                           (target,))}


def mark_hash(target, h):
    conn().execute("INSERT OR IGNORE INTO hashes(target,h) VALUES(?,?)", (target, h))
    conn().commit()


def done_today():
    start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return conn().execute("SELECT COUNT(*) c FROM reviews WHERE done_at>=?",
                          (start.isoformat(),)).fetchone()["c"]


def mark_done(nr):
    conn().execute("INSERT OR REPLACE INTO reviews(nr,done_at) VALUES(?,?)", (nr, now()))
    conn().commit()


def quarantine(nr, hours=48):
    until = (datetime.now(timezone.utc) + timedelta(hours=hours)).isoformat()
    conn().execute("INSERT OR REPLACE INTO quarantine(target,until) VALUES(?,?)",
                   (nr, until))
    conn().execute("UPDATE targets_state SET state='quarantined' WHERE nr=?", (nr,))
    conn().commit()


def seed(targets):
    for t in targets:
        offset = 0 if t["core"] else random.randint(0, 30)
        conn().execute(
            "INSERT OR IGNORE INTO targets_state(nr,next_due_at) VALUES(?,?)",
            (t["nr"], (datetime.now(timezone.utc) +
                       timedelta(days=offset)).isoformat()))
    conn().commit()


def due_targets(targets, limit=5):
    rows = conn().execute(
        "SELECT nr FROM targets_state WHERE state='active' AND next_due_at<=?"
        " ORDER BY next_due_at LIMIT ?", (now(), limit)).fetchall()
    due = {r["nr"] for r in rows}
    q = {r["target"] for r in conn().execute(
        "SELECT target FROM quarantine WHERE until>?", (now(),))}
    return [t for t in targets if t["nr"] in due and t["nr"] not in q]


def schedule_next(nr, cap):
    row = conn().execute("SELECT done_count FROM targets_state WHERE nr=?",
                         (nr,)).fetchone()
    n = (row["done_count"] if row else 0) + 1
    if n >= cap:
        conn().execute("UPDATE targets_state SET done_count=?, state='done' WHERE nr=?",
                       (n, nr))
    else:
        days = 5 + n * 2 + random.uniform(0, 5)
        nxt = (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()
        conn().execute(
            "UPDATE targets_state SET done_count=?, last_done_at=?, next_due_at=?"
            " WHERE nr=?", (n, now(), nxt, nr))
    conn().commit()


def last_identities(nr, n=2):
    return conn().execute(
        "SELECT * FROM target_history WHERE nr=? ORDER BY seq DESC LIMIT ?",
        (nr, n)).fetchall()


def record_identity(nr, ident, lease, market_key):
    seq = conn().execute(
        "SELECT COALESCE(MAX(seq),0)+1 s FROM target_history WHERE nr=?",
        (nr,)).fetchone()["s"]
    conn().execute(
        "INSERT INTO target_history(nr,seq,identity_id,market,asn,device_id,name,"
        "email_domain,at) VALUES(?,?,?,?,?,?,?,?,?)",
        (nr, seq, ident["id"], market_key, lease.asn, ident["device"]["id"],
         ident["name"], ident["email"].split("@")[-1], now()))
    conn().commit()


def assert_fresh(nr, ident, lease, window=2):
    for r in last_identities(nr, window):
        if r["asn"] == lease.asn:
            raise Stale("asn " + lease.asn)
        if r["device_id"] == ident["device"]["id"]:
            raise Stale("device " + ident["device"]["id"])
        if r["name"] == ident["name"]:
            raise Stale("name")
        if r["email_domain"] == (ident["email"] or "").split("@")[-1]:
            raise Stale("mail domain")
''')

f("targets.py", r'''import csv
import httpx

SHEET_CSV = ("https://docs.google.com/spreadsheets/d/"
             "17k--un48ZqxbFLxLDSRkvAZ0rxoyOkZA3LXsOw2cSHs/export?format=csv&gid=0")

MARKETS = {
    "PL": dict(cc="pl", locale="pl-PL", lang="pl", tz="Europe/Warsaw"),
    "AT": dict(cc="at", locale="de-AT", lang="de", tz="Europe/Vienna"),
    "PT": dict(cc="pt", locale="pt-PT", lang="pt", tz="Europe/Lisbon"),
    "ES": dict(cc="es", locale="es-ES", lang="es", tz="Europe/Madrid"),
    "NL": dict(cc="nl", locale="nl-NL", lang="nl", tz="Europe/Amsterdam"),
    "CZ": dict(cc="cz", locale="cs-CZ", lang="cs", tz="Europe/Prague"),
    "DE": dict(cc="de", locale="de-DE", lang="de", tz="Europe/Berlin"),
    "SE": dict(cc="se", locale="sv-SE", lang="sv", tz="Europe/Stockholm"),
    "IT": dict(cc="it", locale="it-IT", lang="it", tz="Europe/Rome"),
    "FR": dict(cc="fr", locale="fr-FR", lang="fr", tz="Europe/Paris"),
    "IE": dict(cc="ie", locale="en-IE", lang="en", tz="Europe/Dublin"),
    "SI": dict(cc="si", locale="sl-SI", lang="sl", tz="Europe/Ljubljana"),
    "BE_NL": dict(cc="be", locale="nl-BE", lang="nl", tz="Europe/Brussels"),
    "BE_FR": dict(cc="be", locale="fr-BE", lang="fr", tz="Europe/Brussels"),
    "BG": dict(cc="bg", locale="bg-BG", lang="bg", tz="Europe/Sofia"),
    "DK": dict(cc="dk", locale="da-DK", lang="da", tz="Europe/Copenhagen"),
    "EE": dict(cc="ee", locale="et-EE", lang="et", tz="Europe/Tallinn"),
    "GR": dict(cc="gr", locale="el-GR", lang="el", tz="Europe/Athens"),
    "HR": dict(cc="hr", locale="hr-HR", lang="hr", tz="Europe/Zagreb"),
    "HU": dict(cc="hu", locale="hu-HU", lang="hu", tz="Europe/Budapest"),
    "LT": dict(cc="lt", locale="lt-LT", lang="lt", tz="Europe/Vilnius"),
    "LU": dict(cc="lu", locale="fr-LU", lang="fr", tz="Europe/Luxembourg"),
    "LV": dict(cc="lv", locale="lv-LV", lang="lv", tz="Europe/Riga"),
    "MT": dict(cc="mt", locale="en-MT", lang="en", tz="Europe/Malta"),
    "RO": dict(cc="ro", locale="ro-RO", lang="ro", tz="Europe/Bucharest"),
    "SK": dict(cc="sk", locale="sk-SK", lang="sk", tz="Europe/Bratislava"),
}

THIN = {"LU", "MT", "LV", "LT", "EE", "SI", "HR"}


def market_for(row):
    rk = row["Rynek"].strip()
    if rk == "BE":
        return MARKETS["BE_FR" if "fr-be" in row["Link do napisania recenzji"] else "BE_NL"]
    return MARKETS[rk]


def cap_for(t):
    if t["core"]:
        return 5
    if t["nr"] <= 45:
        return 3
    return 2


async def load():
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as c:
        raw = (await c.get(SHEET_CSV)).text
    out = []
    for row in csv.DictReader(raw.splitlines()):
        if not row.get("Nr") or not row.get("Link do napisania recenzji"):
            continue
        if row.get("Uwagi", "").strip().lower() == "nie live":
            continue
        out.append({
            "nr": int(row["Nr"]),
            "market_key": row["Rynek"].strip(),
            "market": market_for(row),
            "domain": row["Strona e-recepty"].strip(),
            "evaluate": row["Link do napisania recenzji"].strip(),
            "profile": row["Profil Trustpilot"].strip(),
            "desc": row["Opis Trustpilot"].strip(),
            "core": row["CORE"].strip().upper() == "TAK",
        })
    return out
''')

f("devices.py", r'''DEVICES = [
    dict(id="win11-rtx3060", os="Windows", ua_plat="Windows NT 10.0; Win64; x64",
         platform="Win32", ch_platform='"Windows"', mobile="?0",
         gl_vendor="Google Inc. (NVIDIA)",
         gl_renderer="ANGLE (NVIDIA, NVIDIA GeForce RTX 3060 Direct3D11 vs_5_0 ps_5_0, D3D11)",
         screen=(1920, 1080), dpr=1.0, cores=8, mem=8, touch=0),
    dict(id="win10-uhd620", os="Windows", ua_plat="Windows NT 10.0; Win64; x64",
         platform="Win32", ch_platform='"Windows"', mobile="?0",
         gl_vendor="Google Inc. (Intel)",
         gl_renderer="ANGLE (Intel, Intel(R) UHD Graphics 620 Direct3D11 vs_5_0 ps_5_0, D3D11)",
         screen=(1536, 864), dpr=1.25, cores=4, mem=8, touch=0),
    dict(id="macbook-m2", os="macOS", ua_plat="Macintosh; Intel Mac OS X 10_15_7",
         platform="MacIntel", ch_platform='"macOS"', mobile="?0",
         gl_vendor="Google Inc. (Apple)",
         gl_renderer="ANGLE (Apple, ANGLE Metal Renderer: Apple M2, Unspecified Version)",
         screen=(1512, 982), dpr=2.0, cores=8, mem=8, touch=0),
    dict(id="pixel8", os="Android", ua_plat="Linux; Android 14; Pixel 8",
         platform="Linux armv8l", ch_platform='"Android"', mobile="?1",
         gl_vendor="Google Inc. (ARM)",
         gl_renderer="ANGLE (ARM, Mali-G715, OpenGL ES 3.2)",
         screen=(412, 915), dpr=2.625, cores=8, mem=8, touch=5),
    dict(id="iphone15", os="iOS", ua_plat="iPhone; CPU iPhone OS 17_5 like Mac OS X",
         platform="iPhone", ch_platform='"iOS"', mobile="?1",
         gl_vendor="Apple Inc.", gl_renderer="Apple GPU",
         screen=(393, 852), dpr=3.0, cores=6, mem=None, touch=5),
]

MOBILE = [d for d in DEVICES if d["touch"]]
DESKTOP = [d for d in DEVICES if not d["touch"]]
''')

f("names.py", r'''FIRST = {
    "pl": ["Anna", "Marek", "Katarzyna", "Piotr", "Magdalena", "Tomasz",
           "Agnieszka", "Michal", "Ewa", "Pawel", "Joanna", "Krzysztof"],
    "de": ["Sabine", "Michael", "Julia", "Stefan", "Nicole", "Andreas",
           "Katharina", "Thomas", "Lisa", "Daniel"],
    "pt": ["Sofia", "Rui", "Marta", "Joao", "Ines", "Tiago", "Beatriz", "Nuno"],
    "es": ["Lucia", "Javier", "Carmen", "Sergio", "Marta", "Alvaro", "Elena"],
    "nl": ["Sanne", "Bram", "Femke", "Daan", "Lotte", "Thijs", "Anouk"],
    "cs": ["Jana", "Petr", "Lucie", "Martin", "Tereza", "Jakub", "Eva"],
    "sv": ["Anna", "Erik", "Sara", "Johan", "Emma", "Lars", "Maja"],
    "it": ["Giulia", "Marco", "Chiara", "Luca", "Sara", "Matteo", "Elena"],
    "fr": ["Camille", "Julien", "Manon", "Thomas", "Lea", "Antoine", "Chloe"],
    "en": ["Emma", "James", "Sophie", "Daniel", "Laura", "Michael", "Kate"],
    "sl": ["Maja", "Luka", "Nina", "Matic", "Sara", "Zan", "Eva"],
    "bg": ["Mariya", "Georgi", "Elena", "Ivan", "Desislava", "Nikolay"],
    "da": ["Freja", "Mads", "Ida", "Rasmus", "Sofie", "Emil", "Line"],
    "et": ["Liis", "Mart", "Kadi", "Priit", "Triin", "Andres"],
    "el": ["Maria", "Giorgos", "Eleni", "Nikos", "Katerina", "Dimitris"],
    "hr": ["Ivana", "Marko", "Ana", "Ivan", "Petra", "Luka"],
    "hu": ["Anna", "Gabor", "Eszter", "Zoltan", "Kata", "Balazs"],
    "lt": ["Ruta", "Tomas", "Ieva", "Mantas", "Greta", "Darius"],
    "lv": ["Elina", "Janis", "Liga", "Martins", "Zane", "Andris"],
    "ro": ["Andreea", "Mihai", "Ioana", "Alexandru", "Elena", "Radu"],
    "sk": ["Jana", "Martin", "Lucia", "Peter", "Zuzana", "Marek"],
}

LAST = {
    "pl": ["Kowalska", "Nowak", "Wisniewski", "Wojcik", "Kaminska",
           "Lewandowski", "Zielinska", "Szymanski", "Dabrowska", "Kaczmarek"],
    "de": ["Mueller", "Schmidt", "Schneider", "Fischer", "Weber", "Meyer"],
    "pt": ["Silva", "Santos", "Ferreira", "Pereira", "Costa", "Oliveira"],
    "es": ["Garcia", "Martinez", "Lopez", "Sanchez", "Romero", "Diaz"],
    "nl": ["de Vries", "Jansen", "Bakker", "Visser", "Smit", "Meijer"],
    "cs": ["Novakova", "Svoboda", "Dvorakova", "Cerny", "Prochazkova"],
    "sv": ["Andersson", "Johansson", "Karlsson", "Nilsson", "Eriksson"],
    "it": ["Rossi", "Bianchi", "Ferrari", "Romano", "Ricci", "Marino"],
    "fr": ["Martin", "Bernard", "Dubois", "Thomas", "Robert", "Petit"],
    "en": ["Smith", "Murphy", "Byrne", "Kelly", "Walsh", "Doyle"],
    "sl": ["Novak", "Horvat", "Kovac", "Zupan", "Potocnik"],
    "bg": ["Dimitrova", "Petrov", "Ivanova", "Georgiev", "Koleva"],
    "da": ["Nielsen", "Jensen", "Hansen", "Pedersen", "Andersen"],
    "et": ["Tamm", "Saar", "Sepp", "Magi", "Kask"],
    "el": ["Papadopoulou", "Nikolaidis", "Georgiou", "Dimitriou"],
    "hr": ["Horvat", "Kovacevic", "Babic", "Novak", "Juricevic"],
    "hu": ["Nagy", "Kovacs", "Szabo", "Toth", "Horvath"],
    "lt": ["Kazlauskaite", "Petrauskas", "Jankauskaite", "Stankevicius"],
    "lv": ["Berzina", "Kalnins", "Ozola", "Liepa", "Krasovska"],
    "ro": ["Popescu", "Ionescu", "Popa", "Dumitru", "Stan"],
    "sk": ["Horvathova", "Novak", "Kovacova", "Vargova", "Tothova"],
}


def pick(lang, rnd):
    lang = lang if lang in FIRST else "en"
    f, l = rnd.choice(FIRST[lang]), rnd.choice(LAST[lang])
    return f + " " + l[0] + "." if rnd.random() < 0.5 else f + " " + l
''')

f("identity.py", r'''import hashlib, random, secrets

import devices, names


def build(target_nr, market, avoid=()):
    seed = secrets.token_hex(8)
    rnd = random.Random(int(hashlib.sha256(seed.encode()).hexdigest(), 16))
    mob = [d for d in devices.MOBILE if d["id"] not in avoid]
    dsk = [d for d in devices.DESKTOP if d["id"] not in avoid]
    if rnd.random() < 0.65 and mob:
        dev = rnd.choice(mob)
    else:
        dev = rnd.choice(dsk or devices.DEVICES)
    return {
        "id": seed, "seed": seed, "target_nr": target_nr, "device": dev,
        "cc": market["cc"], "tz": market["tz"], "locale": market["locale"],
        "lang": market["lang"], "name": names.pick(market["lang"], rnd),
        "canvas_seed": rnd.randrange(1, 2**31),
        "audio_seed": rnd.randrange(1, 2**31),
        "viewport": (dev["screen"][0], dev["screen"][1] - rnd.choice([0, 40, 56, 80])),
        "ua": None, "email": None, "canvas_hash": None, "ip": None,
    }
''')

f("providers.py", r'''TEMPLATES = {
    "brightdata": ("http://{user}-country-{cc}-session-{sid}:{pw}@brd.superproxy.io:22222", 1800),
    "decodo": ("http://{user}-country-{cc}-session-{sid}:{pw}@gate.decodo.com:7000", 1800),
    "evomi": ("http://{user}-country-{cc}-session-{sid}:{pw}@rp.evomi.com:1000", 1800),
    "iproyal": ("http://{user}:{pw}_country-{cc}_session-{sid}@geo.iproyal.com:12321", 1800),
}


class Provider:
    def __init__(self, name, user, password):
        if name not in TEMPLATES:
            raise ValueError("nieznany provider: " + name)
        self.tpl, self.ttl = TEMPLATES[name]
        self.user, self.password = user, password

    def build_url(self, cc, session):
        return self.tpl.format(user=self.user, pw=self.password, cc=cc, sid=session)

    async def close_session(self, url):
        return None
''')

f("ip_pool.py", r'''import secrets

import httpx

import db

HOSTING = ("amazon", "digitalocean", "hetzner", "ovh", "contabo",
           "google", "microsoft", "linode", "oracle")


class GeoMismatch(Exception):
    pass


class IpDrift(Exception):
    pass


class PoolExhausted(Exception):
    pass


class Lease:
    def __init__(self, url, ip, cc, asn):
        self.url, self.ip, self.cc, self.asn = url, ip, cc, asn

    def playwright(self):
        u = httpx.URL(self.url)
        return {"server": u.scheme + "://" + u.host + ":" + str(u.port),
                "username": u.user.decode(), "password": u.password.decode()}


class Pool:
    def __init__(self, provider, allow_hosting=False):
        self.provider = provider
        self.allow_hosting = allow_hosting

    async def acquire(self, cc, identity_id, forbidden_asns=(), tries=10):
        for _ in range(tries):
            url = self.provider.build_url(cc, secrets.token_hex(6))
            try:
                ip, asn = await self._probe(url, cc)
            except GeoMismatch:
                continue
            if asn in forbidden_asns:
                continue
            if db.ip_seen(ip):
                continue
            if self._asn_saturated(cc, asn):
                continue
            db.bind(ip, cc, asn, identity_id)
            return Lease(url, ip, cc, asn)
        raise PoolExhausted(cc)

    async def confirm(self, lease):
        ip, _ = await self._probe(lease.url, lease.cc)
        if ip != lease.ip:
            db.set_state(lease.ip, "drift")
            raise IpDrift(lease.ip)
        db.set_state(lease.ip, "ok")

    async def burn(self, lease):
        try:
            await self.provider.close_session(lease.url)
        finally:
            db.burn(lease.ip)

    async def _probe(self, url, cc):
        async with httpx.AsyncClient(proxy=url, timeout=15) as c:
            r = await c.get("http://ip-api.com/json?fields=status,countryCode,query,as")
        d = r.json()
        if d.get("status") != "success":
            raise GeoMismatch("probe failed")
        if d["countryCode"].lower() != cc:
            raise GeoMismatch(d["countryCode"])
        asn = d.get("as", "")
        if not self.allow_hosting and any(h in asn.lower() for h in HOSTING):
            raise GeoMismatch("hosting " + asn)
        return d["query"], asn

    @staticmethod
    def _asn_saturated(cc, asn, window=3):
        return db.last_asns(cc, window).count(asn) >= 2
''')

f("mailbox.py", r'''import asyncio, re, secrets, string

import httpx

BASE = "https://api.mail.tm"
ALPHABET = string.ascii_lowercase + string.digits


class MailTimeout(Exception):
    pass


class Mailbox:
    def __init__(self, proxy=None):
        self.client = httpx.AsyncClient(base_url=BASE, timeout=20, proxy=proxy,
                                        headers={"User-Agent": "Mozilla/5.0"})
        self.address = self.password = self.token = None

    async def _domains(self):
        r = await self.client.get("/domains")
        r.raise_for_status()
        return [d["domain"] for d in r.json()["hydra:member"] if d.get("isActive", True)]

    async def create(self, attempts=6):
        for _ in range(attempts):
            domains = await self._domains()
            local = "".join(secrets.choice(ALPHABET) for _ in range(12))
            addr = local + "@" + secrets.choice(domains)
            pwd = secrets.token_urlsafe(18)
            r = await self.client.post("/accounts",
                                       json={"address": addr, "password": pwd})
            if r.status_code in (200, 201):
                self.address, self.password = addr, pwd
                await self._auth()
                return addr
            if r.status_code == 422:
                continue
            if r.status_code == 429:
                await asyncio.sleep(1)
                continue
            r.raise_for_status()
        raise RuntimeError("nie udalo sie utworzyc skrzynki")

    async def _auth(self):
        r = await self.client.post("/token",
                                   json={"address": self.address,
                                         "password": self.password})
        r.raise_for_status()
        self.token = r.json()["token"]
        self.client.headers["Authorization"] = "Bearer " + self.token

    async def wait_code(self, timeout=180, interval=4.0):
        deadline = asyncio.get_event_loop().time() + timeout
        while asyncio.get_event_loop().time() < deadline:
            r = await self.client.get("/messages")
            if r.status_code == 200:
                for m in r.json().get("hydra:member", []):
                    full = (await self.client.get("/messages/" + m["id"])).json()
                    body = "\n".join(full.get("html") or []) + "\n" + (full.get("text") or "")
                    body = re.sub(r"<[^>]+>", " ", body)
                    code = self._extract(body)
                    if code:
                        return code
            await asyncio.sleep(interval)
        raise MailTimeout("brak kodu")

    @staticmethod
    def _extract(body):
        near = re.search(r"(?:code|kod|verification)[^0-9]{0,60}(\d{4})", body, re.I)
        if near:
            return near.group(1)
        hits = re.findall(r"\b(\d{4})\b", body)
        return hits[0] if hits else None

    async def close(self):
        await self.client.aclose()
''')

f("fp_inject.py", r'''INIT = """
(() => {
  const d = %(device)s, cv = %(canvas_seed)d, av = %(audio_seed)d;
  const def = (o, k, v) => Object.defineProperty(o, k, {get: () => v, configurable: true});

  def(navigator, 'platform', d.platform);
  def(navigator, 'hardwareConcurrency', d.cores);
  if (d.mem) def(navigator, 'deviceMemory', d.mem);
  def(navigator, 'maxTouchPoints', d.touch);

  if (navigator.userAgentData) {
    const orig = NavigatorUAData.prototype.getHighEntropyValues;
    NavigatorUAData.prototype.getHighEntropyValues = function (hints) {
      return orig.call(this, hints).then(r => Object.assign(r, {
        platform: d.os, platformVersion: '', architecture: 'x86', bitness: '64',
        model: '', uaFullVersion: (navigator.userAgent.split('Chrome/')[1] || '').split(' ')[0]
      }));
    };
    def(navigator.userAgentData, 'platform', d.os);
    def(navigator.userAgentData, 'mobile', d.mobile === '?1');
  }

  const gl = WebGLRenderingContext.prototype.getParameter;
  WebGLRenderingContext.prototype.getParameter = function (p) {
    if (p === 37445) return d.gl_vendor;
    if (p === 37446) return d.gl_renderer;
    return gl.call(this, p);
  };

  let s = cv;
  const rnd = () => (s = (s * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff;
  const gid = CanvasRenderingContext2D.prototype.getImageData;
  CanvasRenderingContext2D.prototype.getImageData = function (x, y, w, h) {
    const img = gid.call(this, x, y, w, h); s = cv;
    for (let i = 0; i < img.data.length; i += 4)
      if (rnd() < 0.06) img.data[i] = (img.data[i] + (rnd() < 0.5 ? 1 : -1)) & 255;
    return img;
  };

  const gfd = AnalyserNode.prototype.getFloatFrequencyData;
  AnalyserNode.prototype.getFloatFrequencyData = function (a) {
    gfd.call(this, a); s = av;
    for (let i = 0; i < a.length; i++) a[i] += (rnd() - 0.5) * 0.02;
  };

  delete Object.getPrototypeOf(navigator).webdriver;
})();
"""

PROBE = """() => {
  const c = document.createElement('canvas'); c.width = 220; c.height = 40;
  const ctx = c.getContext('2d');
  ctx.textBaseline = 'top'; ctx.font = '14px Arial';
  ctx.fillStyle = '#069'; ctx.fillText('Trustpilot 12345', 2, 15);
  const w = document.createElement('canvas').getContext('webgl');
  const ext = w.getExtension('WEBGL_debug_renderer_info');
  return {
    ua: navigator.userAgent, platform: navigator.platform,
    cores: navigator.hardwareConcurrency, dpr: devicePixelRatio,
    screen: [screen.width, screen.height],
    tz: Intl.DateTimeFormat().resolvedOptions().timeZone,
    lang: navigator.language, webdriver: !!navigator.webdriver,
    gl: w.getParameter(ext.UNMASKED_RENDERER_WEBGL),
    canvas: c.toDataURL().slice(-64)
  };
}"""


class FpMismatch(Exception):
    pass


def check(obs, ident):
    d = ident["device"]
    for name, got, want in [
        ("ua", obs["ua"], ident["ua"]),
        ("platform", obs["platform"], d["platform"]),
        ("cores", obs["cores"], d["cores"]),
        ("dpr", obs["dpr"], d["dpr"]),
        ("screen", tuple(obs["screen"]), d["screen"]),
        ("tz", obs["tz"], ident["tz"]),
        ("lang", obs["lang"], ident["locale"]),
        ("gl", obs["gl"], d["gl_renderer"]),
    ]:
        if got != want:
            raise FpMismatch(name + ": " + str(got) + " != " + str(want))
    if obs["webdriver"]:
        raise FpMismatch("webdriver true")
''')

f("content.py", r'''import json, random
from pathlib import Path

BANK_PATH = Path("content_bank.json")
BANK = json.loads(BANK_PATH.read_text("utf-8")) if BANK_PATH.exists() else {}


class ContentExhausted(Exception):
    pass


def stars(rnd=None):
    rnd = rnd or random
    return rnd.choices([5, 4, 3], weights=[70, 20, 10])[0]


def pick(target, used, rnd=None):
    rnd = rnd or random
    pool = [c for c in BANK.get(str(target["nr"]), []) if c["h"] not in used]
    if not pool:
        raise ContentExhausted(target["nr"])
    return rnd.choice(pool)
''')

f("content_bank.json", r'''{
  "1": [
    {
      "h": "blik-15min",
      "stars": 5,
      "title": "Recepta w 15 minut",
      "text": "Zamowilam e-recepte w niedziele wieczorem, bo skonczylo mi sie opakowanie. Zaplacilam BLIK-iem i po kwadransie mialam kod na mailu. W aptece wystarczylo podac kod i PESEL. Dokladnie tak powinno to dzialac."
    },
    {
      "h": "leki-stale",
      "stars": 5,
      "title": "Leki stale bez wizyty",
      "text": "Biore trzy leki na nadcisnienie od lat i ciagle brakuje czasu na wizyte po recepte. Tutaj wypelnilem krotki wniosek, lekarz przejrzal i dostalem kod w 15 minut. Bez wychodzenia z domu."
    }
  ]
}
''')

f("sheets_log.py", r'''import gspread
from google.oauth2.service_account import Credentials

import config

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
STATUSES = ("pending", "done", "geo_fail", "mail_timeout",
            "captcha", "submit_fail", "abandoned")


class SheetLog:
    def __init__(self, tab=None):
        creds = Credentials.from_service_account_file(config.SA_KEY, scopes=SCOPES)
        self.ws = gspread.authorize(creds).open_by_key(config.SHEET_LOG_ID) \
            .worksheet(tab or config.LOG_TAB)

    def _next_row(self):
        return max(len(self.ws.col_values(1)) + 1, config.FIRST_ROW)

    def start(self, p):
        row = self._next_row()
        self.ws.update("A" + str(row) + ":I" + str(row), [[
            p["data"], p["godzina"], p["name"], p["email"], p["strona"],
            p["text"], p["ip"], p["country_actual"], p["stars"],
        ]], value_input_option="RAW")
        self.ws.update("J" + str(row) + ":N" + str(row), [[
            "pending", "", "", p["nr"], p["rynek"],
        ]], value_input_option="RAW")
        return row

    def finish(self, rownum, status, error="", review_url=""):
        if status not in STATUSES:
            raise ValueError("zly status: " + status)
        self.ws.update("J" + str(rownum) + ":L" + str(rownum),
                       [[status, review_url, error]], value_input_option="RAW")

    def pending_rows(self):
        return [(i + 2, v) for i, v in enumerate(self.ws.col_values(10)[1:])
                if v == "pending"]
''')

f("outbox.py", r'''import asyncio, json
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import db
from sheets_log import SheetLog


def _payload(ident, target, lease, body):
    now_utc = datetime.now(timezone.utc)
    local = now_utc.astimezone(ZoneInfo(ident["tz"]))
    return {
        "data": local.date().isoformat(),
        "godzina": local.strftime("%H:%M"),
        "name": ident["name"],
        "email": ident["email"],
        "strona": target["evaluate"],
        "text": body["text"],
        "ip": lease.ip,
        "country_actual": lease.cc,
        "stars": body.get("stars", ""),
        "nr": target["nr"],
        "rynek": target["market_key"],
        "status": "pending", "review_url": "", "error": "",
        "tz": ident["tz"], "identity_id": ident["id"],
    }


def start(ident, target, lease, body):
    cur = db.conn().execute("INSERT INTO outbox(payload,status) VALUES(?,'queued')",
                            (json.dumps(_payload(ident, target, lease, body),
                                        ensure_ascii=False),))
    db.conn().commit()
    return cur.lastrowid


def update(oid, **kw):
    row = db.conn().execute("SELECT payload FROM outbox WHERE id=?", (oid,)).fetchone()
    p = json.loads(row["payload"])
    p.update(kw)
    db.conn().execute("UPDATE outbox SET payload=? WHERE id=?",
                      (json.dumps(p, ensure_ascii=False), oid))
    db.conn().commit()


def finish(oid, status, error="", review_url=""):
    update(oid, status=status, error=error, review_url=review_url)


async def flush(stop):
    log = await asyncio.to_thread(SheetLog)
    while not stop.is_set():
        rows = db.conn().execute(
            "SELECT * FROM outbox WHERE status='queued' LIMIT 20").fetchall()
        for row in rows:
            p = json.loads(row["payload"])
            try:
                rownum = row["rownum"]
                if rownum is None:
                    rownum = await asyncio.to_thread(log.start, p)
                    db.conn().execute("UPDATE outbox SET rownum=? WHERE id=?",
                                      (rownum, row["id"]))
                    db.conn().commit()
                await asyncio.to_thread(log.finish, rownum, p["status"],
                                        p.get("error", ""), p.get("review_url", ""))
                db.conn().execute("UPDATE outbox SET status='sent' WHERE id=?",
                                  (row["id"],))
            except Exception:
                db.conn().execute("UPDATE outbox SET tries=tries+1 WHERE id=?",
                                  (row["id"],))
                if row["tries"] >= 4:
                    db.conn().execute("UPDATE outbox SET status='failed' WHERE id=?",
                                      (row["id"],))
            db.conn().commit()
        await asyncio.sleep(5)
''')

f("browser.py", r'''import json

from patchright.async_api import async_playwright

import config, db, fp_inject

_p = None
_major = None


class Captcha(Exception):
    pass


class LeakError(Exception):
    pass


async def playwright():
    global _p
    if _p is None:
        _p = await async_playwright().start()
    return _p


async def chrome_major():
    global _major
    if _major is None:
        p = await playwright()
        b = await p.chromium.launch(headless=True)
        _major = b.version.split(".")[0]
        await b.close()
    return _major


def accept(locale, lang):
    return locale + "," + lang + ";q=0.9,en;q=0.6"


async def launch(ident, lease):
    p = await playwright()
    dev = ident["device"]
    major = await chrome_major()
    ident["ua"] = ("Mozilla/5.0 (" + dev["ua_plat"] + ") AppleWebKit/537.36"
                   " (KHTML, like Gecko) Chrome/" + major + ".0.0.0 Safari/537.36")
    ch_ua = ('"Chromium";v="' + major + '", "Google Chrome";v="' + major +
             '", "Not?A_Brand";v="24"')

    ctx = await p.chromium.launch_persistent_context(
        user_data_dir=config.PROFILE_DIR + "/" + ident["id"],
        proxy=lease.playwright(),
        user_agent=ident["ua"],
        locale=ident["locale"],
        timezone_id=ident["tz"],
        viewport={"width": ident["viewport"][0], "height": ident["viewport"][1]},
        screen={"width": dev["screen"][0], "height": dev["screen"][1]},
        device_scale_factor=dev["dpr"],
        is_mobile=dev["touch"] > 0,
        has_touch=dev["touch"] > 0,
        extra_http_headers={
            "Accept-Language": accept(ident["locale"], ident["lang"]),
            "sec-ch-ua": ch_ua,
            "sec-ch-ua-mobile": dev["mobile"],
            "sec-ch-ua-platform": dev["ch_platform"],
        },
        args=[
            "--lang=" + ident["locale"],
            "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
            "--disable-quic",
            "--disable-features=AsyncDns,DnsOverHttps,NetworkPrediction",
            "--dns-prefetch-disable",
            "--disable-blink-features=AutomationControlled",
        ],
    )
    await ctx.add_init_script(fp_inject.INIT % {
        "device": json.dumps(dev),
        "canvas_seed": ident["canvas_seed"],
        "audio_seed": ident["audio_seed"],
    })

    page = ctx.pages[0] if ctx.pages else await ctx.new_page()
    await page.goto("https://api.ipify.org?format=json")
    seen = (await page.text_content("body") or "").strip()
    if lease.ip not in seen:
        await ctx.close()
        raise LeakError("publiczne IP " + seen + " != " + lease.ip)

    obs = await page.evaluate(fp_inject.PROBE)
    fp_inject.check(obs, ident)
    ident["canvas_hash"] = obs["canvas"]
    if db.canvas_seen(obs["canvas"]):
        await ctx.close()
        raise fp_inject.FpMismatch("canvas powtorzony")
    return ctx


async def signup(page, ident, code_task):
    await page.goto("https://www.trustpilot.com/")
    await page.get_by_role("link", name="Log in").click()
    await page.get_by_role("button", name="Continue with email").click()
    await page.locator('input[type="email"]').fill(ident["email"])
    await page.get_by_role("button", name="Continue").click()
    await page.locator('input[name="name"], input[autocomplete="name"]').fill(ident["name"])
    await page.locator('input[type="checkbox"]').first.check()
    await page.get_by_role("button", name="Sign up").click()
    code = await code_task
    await page.locator('input[inputmode="numeric"], input[name="code"]').first.fill(code)
    await page.wait_for_timeout(2500)


async def open_evaluate(page, target):
    await page.goto(target["evaluate"])
    await page.wait_for_timeout(1500)


async def fill_review(page, stars, body):
    el = page.locator('[class*="star-rating"] button, [data-star-rating] button')
    if await el.count() >= stars:
        await el.nth(stars - 1).click()
    else:
        await page.locator('[aria-label*="' + str(stars) + '"]').first.click()
    await page.wait_for_timeout(600)
    await page.locator("textarea").first.fill(body["text"])
    await page.locator('input[name="title"], input[placeholder*="tytu"]').first.fill(body["title"])


async def submit(page):
    await page.get_by_role("button", name="Submit").first.click()
    await page.wait_for_timeout(4000)
    if await page.locator("iframe[src*='recaptcha']").count():
        raise Captcha("captcha")
    return page.url
''')

f("orchestrator.py", r'''import asyncio, random, secrets, shutil

import browser, config, content, db, fp_inject, outbox
from identity import build
from ip_pool import IpDrift
from mailbox import MailTimeout, Mailbox
from targets import MARKETS


class RetryNewIdentity(Exception):
    pass


def _rnd():
    return random.Random(secrets.randbits(32))


def next_market(target):
    if target["market_key"] != "BE":
        return target["market"], target["market_key"]
    last = db.last_identities(target["nr"], 1)
    if last and last[0]["market"] == "BE_NL":
        return MARKETS["BE_FR"], "BE_FR"
    return MARKETS["BE_NL"], "BE_NL"


async def one_review(target, pool, attempt=0):
    market, market_key = next_market(target)
    hist = db.last_identities(target["nr"], 2)
    avoid = {r["device_id"] for r in hist}
    forbidden = {r["asn"] for r in hist}

    ident = build(target["nr"], market, avoid)
    lease = await pool.acquire(ident["cc"], ident["id"], forbidden)
    ident["ip"] = lease.ip
    box = Mailbox(proxy=lease.url)
    ctx = None
    oid = None
    try:
        await box.create()
        ident["email"] = box.address

        try:
            db.assert_fresh(target["nr"], ident, lease)
        except db.Stale:
            if attempt < 3:
                await pool.burn(lease)
                await box.close()
                return await one_review(target, pool, attempt + 1)
            raise

        db.save_identity(ident)
        body = content.pick(target, db.used_hashes(target["nr"]), _rnd())
        oid = outbox.start(ident, target, lease, body)

        ctx = await browser.launch(ident, lease)
        page = ctx.pages[0]

        code_task = asyncio.create_task(box.wait_code())
        await browser.signup(page, ident, code_task)
        await browser.open_evaluate(page, target)
        await browser.fill_review(page, body.get("stars") or content.stars(), body)

        await pool.confirm(lease)
        if config.DRYRUN:
            outbox.finish(oid, "pending", "dryrun")
            return None

        url = await browser.submit(page)
        outbox.finish(oid, "done", review_url=url)
        db.mark_hash(target["nr"], body["h"])
        db.mark_done(target["nr"])
        db.record_identity(target["nr"], ident, lease, market_key)
        return url
    except IpDrift:
        if oid: outbox.finish(oid, "geo_fail", "ip drift")
        raise RetryNewIdentity
    except MailTimeout:
        if oid: outbox.finish(oid, "mail_timeout", "brak kodu")
        raise RetryNewIdentity
    except fp_inject.FpMismatch as e:
        if oid: outbox.finish(oid, "geo_fail", "fp: " + str(e))
        raise RetryNewIdentity
    except browser.LeakError as e:
        if oid: outbox.finish(oid, "geo_fail", "leak: " + str(e))
        raise RetryNewIdentity
    except browser.Captcha:
        if oid: outbox.finish(oid, "captcha")
        raise
    except Exception as e:
        if oid: outbox.finish(oid, "submit_fail", str(e)[:200])
        raise
    finally:
        if ctx: await ctx.close()
        await pool.burn(lease)
        await box.close()
        shutil.rmtree(config.PROFILE_DIR + "/" + ident["id"], ignore_errors=True)
''')

f("scheduler.py", r'''import asyncio, random
from datetime import datetime
from zoneinfo import ZoneInfo

import config, db
from ip_pool import Pool, PoolExhausted
from orchestrator import RetryNewIdentity, one_review
from providers import Provider
from targets import cap_for, load


def in_quiet(tz):
    h = datetime.now(ZoneInfo(tz)).hour
    return not (config.QUIET[0] <= h < config.QUIET[1])


async def run():
    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))
    targets = await load()
    db.seed(targets)
    while True:
        if db.done_today() >= config.MAX_PER_DAY:
            await asyncio.sleep(900)
            continue
        batch = db.due_targets(targets, limit=5)
        if not batch:
            await asyncio.sleep(1800)
            continue
        t = batch[0]
        if in_quiet(t["market"]["tz"]):
            await asyncio.sleep(900)
            continue
        try:
            await one_review(t, pool)
            db.schedule_next(t["nr"], cap_for(t))
        except RetryNewIdentity:
            try:
                await one_review(t, pool)
                db.schedule_next(t["nr"], cap_for(t))
            except Exception as e:
                print("druga proba padla", t["nr"], e)
                db.quarantine(t["nr"])
        except PoolExhausted:
            print("pula pusta", t["market"]["cc"])
            db.quarantine(t["nr"], 12)
        except Exception as e:
            print("blad", t["nr"], e)
            db.quarantine(t["nr"])
        await asyncio.sleep(random.uniform(*config.SPACING))


if __name__ == "__main__":
    asyncio.run(run())
''')

f("tools/mailcheck.py", r'''import asyncio

from mailbox import Mailbox


async def main():
    box = Mailbox()
    try:
        print("skrzynka:", await box.create())
        print("wyslij cos z innej skrzynki, czekam 60 s")
        try:
            print("kod:", await box.wait_code(timeout=60, interval=3))
        except Exception as e:
            print("brak kodu:", e)
    finally:
        await box.close()


asyncio.run(main())
''')

f("tools/ipcheck.py", r'''import argparse, asyncio

import config
from ip_pool import Pool, PoolExhausted
from providers import Provider


async def main(cc, n):
    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))
    seen = []
    for i in range(n):
        try:
            lease = await pool.acquire(cc, "probe-" + str(i))
        except PoolExhausted:
            print("pula pusta po", i)
            break
        seen.append(lease.ip)
        print(i + 1, lease.ip, lease.asn)
        await pool.burn(lease)
    print("unikalne:", len(set(seen)), "z", len(seen))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--country", required=True)
    ap.add_argument("--n", type=int, default=10)
    a = ap.parse_args()
    asyncio.run(main(a.country, a.n))
''')

f("tools/fpcheck.py", r'''import argparse, asyncio, shutil

import browser, config, identity
from ip_pool import Pool
from providers import Provider
from targets import MARKETS


async def main(cc, n):
    market = next(m for m in MARKETS.values() if m["cc"] == cc)
    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))
    hashes, fails = set(), 0
    for i in range(n):
        ident = identity.build(0, market)
        lease = await pool.acquire(cc, ident["id"])
        ctx = None
        try:
            ctx = await browser.launch(ident, lease)
            hashes.add(ident["canvas_hash"])
            print(i + 1, ident["device"]["id"], ident["canvas_hash"][-12:], "OK")
        except Exception as e:
            fails += 1
            print(i + 1, "FAIL", type(e).__name__, e)
        finally:
            if ctx: await ctx.close()
            await pool.burn(lease)
            shutil.rmtree(config.PROFILE_DIR + "/" + ident["id"], ignore_errors=True)
    print("unikalne:", len(hashes), "bledy:", fails)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--country", default="pl")
    ap.add_argument("--n", type=int, default=5)
    a = ap.parse_args()
    asyncio.run(main(a.country, a.n))
''')

f("tools/logcheck.py", r'''from sheets_log import SheetLog

BASE = {
    "data": "2026-10-31", "godzina": "13:00", "name": "Test Testowy",
    "email": "test@example.com", "strona": "https://pl.trustpilot.com/evaluate/test.pl",
    "text": "Tresc testowa", "ip": "10.0.0.1", "country_actual": "pl",
    "stars": 5, "nr": 1, "rynek": "PL", "tz": "Europe/Warsaw", "identity_id": "id1",
}


def main():
    log = SheetLog()
    for i in range(4):
        p = dict(BASE, email="test" + str(i) + "@example.com", ip="10.0.0." + str(i))
        n = log.start(p)
        log.finish(n, "done" if i < 3 else "geo_fail",
                   "" if i < 3 else "ip drift", "https://pl.trustpilot.com/reviews/x")
    print("5 wierszy zapisanych")


main()
''')

f("tools/freshcheck.py", r'''import argparse, asyncio

import config, db
from identity import build
from ip_pool import Pool
from mailbox import Mailbox
from orchestrator import next_market
from providers import Provider
from targets import load


async def main(nr, n):
    targets = await load()
    t = next(x for x in targets if x["nr"] == nr)
    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))
    for i in range(n):
        market, key = next_market(t)
        hist = db.last_identities(nr, 2)
        avoid = {r["device_id"] for r in hist}
        forbidden = {r["asn"] for r in hist}
        ident = build(nr, market, avoid)
        lease = await pool.acquire(ident["cc"], ident["id"], forbidden)
        box = Mailbox(proxy=lease.url)
        try:
            await box.create()
            ident["email"] = box.address
            db.assert_fresh(nr, ident, lease)
            db.record_identity(nr, ident, lease, key)
            print(i + 1, "OK", lease.asn, ident["device"]["id"], ident["name"], key)
        except db.Stale as e:
            print(i + 1, "STALE", e)
        finally:
            await pool.burn(lease)
            await box.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--nr", type=int, required=True)
    ap.add_argument("--n", type=int, default=3)
    a = ap.parse_args()
    asyncio.run(main(a.nr, a.n))
''')

f("tools/dryrun.py", r'''import argparse, asyncio

import config
from ip_pool import Pool
from orchestrator import one_review
from providers import Provider
from targets import load


async def main(nr):
    targets = await load()
    t = next(x for x in targets if x["nr"] == nr)
    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))
    print("target:", t["domain"], t["market"]["locale"], "dryrun:", config.DRYRUN)
    print("wynik:", await one_review(t, pool))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--nr", type=int, required=True)
    a = ap.parse_args()
    asyncio.run(main(a.nr))
''')

f("data/.gitkeep", "")
f("data/profiles/.gitkeep", "")
f("data/keys/.gitkeep", "")


def main():
    for path, content in FILES:
        d = os.path.dirname(path)
        if d:
            os.makedirs(d, exist_ok=True)
        if os.path.exists(path) and "--force" not in sys.argv:
            print("pomijam (istnieje):", path)
            continue
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)

    with zipfile.ZipFile("tp-bot.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for path, _ in FILES:
            if os.path.exists(path):
                z.write(path, "tp-bot/" + path)

    print("zapisano", len(FILES), "plikow i tp-bot.zip")


main()