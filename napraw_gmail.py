# -*- coding: utf-8 -*-
"""Przelaczenie tp-bot na gmail-only ze schematem email + imap_password.

Uruchom z katalogu glownego repo:  python napraw_gmail.py
Podglad bez zmian:                 python napraw_gmail.py --dry

Naprawia:
 1. config.py - MAIL_PROVIDER=gmail, GMAIL_DEAD, MAX_PER_ACCOUNT_DAY, GMAIL_NO_ALIAS
 2. .env / .env.example - klucze gmail-only
 3. mailbox.py - PASS_KEYS zna imap_password
 4. mailbox.py - loader kont: JSON albo txt "email:haslo", dopisanie @gmail.com,
    usuwanie spacji z hasla aplikacji
 5. mailbox.py - dead-lista, limit per konto, atomowy zapis, brak filtra domenowego
 6. mailbox.py - _gmail_create z retry, MailPoolEmpty po limicie dziennym
 7. mailbox.py - logowanie bazowym adresem i haslem bez spacji
 8. mailbox.py - _imap_check zamiast czyszczenia skrzynki, filtr odbiorcy w _imap_fetch,
    wlasciwe foldery spam Gmaila
 9. mailbox.py - pool_left() liczy wolne gmaila
10. db.py - kolumna mail_store.user, tabela mail_use, licznik per konto, assert_fresh
11. verify.py - login bazowym adresem, haslo bez spacji, fallback _konto na plik gmaili
12. tools/mailcheck.py - format email + imap_password, txt, dead-lista
13. scheduler.py - alert mowi o wolnych gmailach
14. tools/xoauth.py - brakujacy import sys
"""
import py_compile
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DRY = "--dry" in sys.argv
BAK = ".przed-gmail.bak"
zmiany, bledy = 0, 0


def podmien(wzg, old, new, tag, ile=1):
    global zmiany, bledy
    p = ROOT / wzg
    if not p.exists():
        print("  BRAK PLIKU:", wzg)
        bledy += 1
        return
    s = p.read_text(encoding="utf-8")
    if old not in s:
        if new in s:
            print("  pomijam (juz poprawione):", tag)
            return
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


def env_klucz(wzg, klucz, wartosc):
    global zmiany
    p = ROOT / wzg
    if not p.exists():
        print("  BRAK PLIKU:", wzg)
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
STARY_PROVIDER = 'MAIL_PROVIDER = os.getenv("MAIL_PROVIDER", "mix")'
NOWY_PROVIDER = 'MAIL_PROVIDER = os.getenv("MAIL_PROVIDER", "gmail")'

STARE_KONTA = ('GMAIL_ACCOUNTS = _abs(os.getenv("GMAIL_ACCOUNTS", '
               '"data/gmail_accounts.json"))')
NOWE_KONTA = STARE_KONTA + """
GMAIL_DEAD = _abs(os.getenv("GMAIL_DEAD", "data/gmail_accounts.dead.json"))
MAX_PER_ACCOUNT_DAY = int(os.getenv("MAX_PER_ACCOUNT_DAY", "2"))
GMAIL_NO_ALIAS = os.getenv("GMAIL_NO_ALIAS", "0") == "1"
"""

# ---------------------------------------------------------------- 3. klucze
STARE_KLUCZE = '''PASS_KEYS = ("pass", "password", "haslo", "hasło", "pwd", "app_pass",
             "app_password", "haslo_aplikacji")'''
NOWE_KLUCZE = '''PASS_KEYS = ("imap_password", "imap_pass", "imap", "pass", "password",
             "haslo", "hasło", "pwd", "app_pass", "app_password",
             "haslo_aplikacji")'''

# --------------------------------------------------------- 4/5. helpery kont
STARE_SCIEZKI = '''def _pool_path():
    return Path(getattr(config, "MAIL_POOL", "data/mail_accounts.json"))'''

NOWE_SCIEZKI = STARE_SCIEZKI + r'''


def _norm(e):
    """Jeden wpis -> {"email", "imap_password", ...reszta}. None, gdy nieuzywalny."""
    if isinstance(e, str):
        if ":" not in e:
            return None
        u, p = e.split(":", 1)
        baza = {}
    elif isinstance(e, dict):
        u, p = _pick(e, USER_KEYS)[1], _pick(e, PASS_KEYS)[1]
        baza = dict(e)
    else:
        return None
    u, p = (u or "").strip(), (p or "").replace(" ", "")
    if not u or not p:
        return None
    if "@" not in u:
        u += "@gmail.com"
    for k in ("user", "pass", "app_pass", "app_password"):
        baza.pop(k, None)
    baza["email"] = u
    baza["imap_password"] = p
    return baza


def _accounts_load():
    """Konta z pliku: JSON (lista/wpisy) albo txt "email:haslo"."""
    path = _accounts_path()
    if not path.exists():
        raise SystemExit("brak pliku kont Gmail: " + str(path))
    txt = path.read_text(encoding="utf-8-sig", errors="replace").strip()
    raw = []
    if txt[:1] in "[{":
        try:
            dane = json.loads(re.sub(r",(\s*[}\]])", r"\1", txt))
        except json.JSONDecodeError:
            dane = []
        if isinstance(dane, list):
            raw = dane
        elif isinstance(dane, dict):
            raw = next((v for v in dane.values() if isinstance(v, list)), [])
    else:
        raw = [l for l in txt.splitlines()
               if l.strip() and not l.lstrip().startswith("#")]
    out = []
    for e in raw:
        n = _norm(e)
        if n:
            out.append(n)
    return out


def _dead_set():
    p = Path(config.GMAIL_DEAD)
    if not p.exists():
        return set()
    try:
        dane = json.loads(p.read_text(encoding="utf-8-sig") or "[]")
    except Exception:
        return set()
    out = set()
    for x in (dane if isinstance(dane, list) else []):
        if isinstance(x, dict):
            out.add(str(x.get("email", "")).lower())
        else:
            n = _norm(x)
            if n:
                out.add(n["email"].lower())
    return out


def _accounts_mark_dead(adres, powod):
    p = Path(config.GMAIL_DEAD)
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        rows = json.loads(p.read_text("utf-8") or "[]")
    except Exception:
        rows = []
    rows = [r for r in rows if str(r.get("email", "")).lower() != adres.lower()]
    rows.append({"email": adres, "why": powod[:120],
                 "at": datetime.now(timezone.utc).isoformat()})
    _zapis(p, rows)
'''

# ------------------------------------------------ 6/7. tworzenie skrzynki
STARY_GMAIL = '''    async def _gmail_create(self, forbidden):
        acc = self._accounts_pick(forbidden)
        user, pw = _pick(acc, USER_KEYS)[1], _pick(acc, PASS_KEYS)[1]
        if not user or not pw:
            raise RuntimeError("konto gmail bez loginu/hasla w pliku: "
                               + str(acc.get("email") or acc.get("user")))
        self.address = _alias(user)
        self._host = "imap.gmail.com"
        self._cred = (user, pw)
        db.save_mail_cred(self.address, "gmail", password=pw, host=self._host)
        await asyncio.to_thread(self._imap_clear)'''

NOWY_GMAIL = '''    async def _gmail_create(self, forbidden, attempt=0):
        if db.provider_today("gmail") >= config.MAX_GMAIL_DAY:
            raise MailPoolEmpty("dzienny limit gmail: "
                                + str(config.MAX_GMAIL_DAY))
        acc = self._accounts_pick(forbidden)
        user, pw = acc["email"], acc["imap_password"]
        self.address = user if getattr(config, "GMAIL_NO_ALIAS", False) \\
            else _alias(user)
        self._host = "imap.gmail.com"
        self._cred = (user, pw)
        self._oauth = False
        try:
            await asyncio.to_thread(self._imap_check)
        except imaplib.IMAP4.error as e:
            _accounts_mark_dead(user, "AUTH " + str(e)[:80])
            print("   [gmail] martwe konto", user, str(e)[:80])
            if attempt < 5:
                return await self._gmail_create(forbidden, attempt + 1)
            raise
        except Exception as e:
            print("   [gmail] imap", type(e).__name__, str(e)[:80])
            if attempt < 3:
                return await self._gmail_create(forbidden, attempt + 1)
            raise
        db.gmail_use(user)
        db.save_mail_cred(self.address, "gmail", password=pw, host=self._host,
                          user=user)
        return self.address'''

STARY_PICK = '''    def _accounts_pick(self, forbidden=()):
        path = _accounts_path()
        if not path.exists():
            raise SystemExit("brak pliku kont Gmail: " + str(path))
        acc = [a for a in _read_json(path) if isinstance(a, dict)]
        if not acc:
            raise SystemExit("plik kont Gmail jest pusty")
        bad = {d.lower() for d in forbidden}
        today = date.today()
        wolne = []
        for a in acc:
            adres = _pick(a, USER_KEYS)[1]
            if not adres:
                continue
            if adres.split("@")[-1].lower() in bad:
                continue
            try:
                d = date.fromisoformat(a.get("last_used") or "")
            except ValueError:
                wolne.append(a)
                continue
            if (today - d).days >= LOCK_DAYS:
                wolne.append(a)
        if not wolne:
            wolne = [a for a in acc if _pick(a, USER_KEYS)[1]]
        wybor = secrets.choice(wolne)
        wybor["last_used"] = today.isoformat()
        path.write_text(json.dumps(acc, ensure_ascii=False, indent=2), "utf-8")
        return wybor'''

NOWY_PICK = '''    def _accounts_pick(self, forbidden=()):
        """Konto spoza dead-listy, z limitem dziennym i blokada LOCK_DAYS."""
        acc = _accounts_load()
        if not acc:
            raise MailPoolEmpty("brak kont Gmail w " + str(_accounts_path()))
        dead = _dead_set()
        today = date.today()
        wolne = []
        for a in acc:
            if a["email"].lower() in dead:
                continue
            if db.gmail_today(a["email"]) >= config.MAX_PER_ACCOUNT_DAY:
                continue
            try:
                d = date.fromisoformat(a.get("last_used") or "")
            except ValueError:
                wolne.append(a)
                continue
            if (today - d).days >= LOCK_DAYS:
                wolne.append(a)
        if not wolne:
            wolne = [a for a in acc if a["email"].lower() not in dead
                     and db.gmail_today(a["email"]) < config.MAX_PER_ACCOUNT_DAY]
        if not wolne:
            raise MailPoolEmpty("brak wolnych kont Gmail")
        wybor = secrets.choice(wolne)
        for a in acc:
            if a["email"].lower() == wybor["email"].lower():
                a["last_used"] = today.isoformat()
        _zapis(_accounts_path(), acc)
        return wybor'''

# -------------------------------------------------------------- 7. logowanie
STARY_LOGIN = r'''    def _login(self):
        if self._oauth:
            tok = asyncio.run(xoauth.token(self.address))
            box = imaplib.IMAP4_SSL(self._host, 993, timeout=20)
            box.authenticate("XOAUTH2", lambda _: (
                "user=" + self.address + "\x01auth=Bearer " + tok + "\x01\x01").encode())
        else:
            user, pw = (self._cred or ("", ""))
            if not user or not pw:
                raise RuntimeError("brak loginu/hasla dla " + str(self.address))
            box = imaplib.IMAP4_SSL(self._host, 993, timeout=20)
            box.login(user, pw)
        box.select("INBOX")
        return box'''

NOWY_LOGIN = r'''    def _login(self):
        user, pw = (self._cred or ("", ""))
        if self._oauth:
            tok = asyncio.run(xoauth.token(self.address))
            box = imaplib.IMAP4_SSL(self._host, 993, timeout=20)
            box.authenticate("XOAUTH2", lambda _: (
                "user=" + (user or self.address)
                + "\x01auth=Bearer " + tok + "\x01\x01").encode())
        else:
            if not user or not pw:
                raise RuntimeError("brak loginu/hasla dla " + str(self.address))
            box = imaplib.IMAP4_SSL(self._host, 993, timeout=20)
            box.login(user, pw.replace(" ", ""))
        box.select("INBOX")
        return box'''

# ------------------------------------------- 8. sprawdzenie zamiast czyszczenia
STARY_CLEAR = r'''    def _imap_clear(self):
        box = self._login()
        try:
            typ, data = box.search(None, "UNSEEN")
            ids = data[0].split()
            if ids:
                box.store(b",".join(ids), "+FLAGS", "\\Seen")
        finally:
            try:
                box.logout()
            except Exception:
                pass'''

NOWY_CLEAR = r'''    def _imap_check(self):
        """Sam test logowania. Nie kasuje UNSEEN, zeby nie zjadac kodow
        rownoleglej sesji na tym samym koncie bazowym."""
        box = self._login()
        try:
            box.noop()
        finally:
            try:
                box.logout()
            except Exception:
                pass

    def _spam_foldery(self, box):
        out = []
        try:
            typ, data = box.list()
            if typ == "OK":
                for raw in (data or []):
                    s = raw.decode("latin-1", "ignore")
                    if re.search(r'"(?:[^"]*/)?(spam|junk)[^"]*"', s, re.I):
                        out.append(s.rsplit(" ", 1)[-1].strip())
        except Exception:
            pass
        return out or ['"[Gmail]/Spam"']'''

STARY_FETCH = r'''    def _imap_fetch(self):
        box = self._login()
        try:
            for folder in ('INBOX', '"Junk Email"', '"Junk"'):
                try:
                    typ, _ = box.select(folder)
                except Exception:
                    continue
                if typ != "OK":
                    continue
                typ, data = box.search(None, "UNSEEN")
                if typ != "OK":
                    continue
                for i in reversed(data[0].split()[-5:]):
                    typ, msg = box.fetch(i, "(RFC822)")
                    if typ != "OK":
                        continue
                    parsed = email.message_from_bytes(msg[0][1])
                    czesci = []
                    if parsed.is_multipart():
                        for part in parsed.walk():
                            if part.get_content_type() == "text/plain":
                                czesci.append((part.get_payload(decode=True) or b"")
                                              .decode("utf-8", "ignore"))
                    else:
                        czesci.append((parsed.get_payload(decode=True) or b"")
                                      .decode("utf-8", "ignore"))
                    kod = _extract("\n".join(czesci) + " "
                                   + (parsed.get("Subject") or ""))
                    if kod:
                        return kod
            return None
        finally:
            try:
                box.logout()
            except Exception:
                pass'''

NOWY_FETCH = r'''    def _imap_fetch(self):
        box = self._login()
        ja = str(self.address).lower()
        try:
            for folder in (["INBOX"] + self._spam_foldery(box)):
                try:
                    typ, _ = box.select(folder)
                except Exception:
                    continue
                if typ != "OK":
                    continue
                typ, data = box.search(None, "UNSEEN")
                if typ != "OK":
                    continue
                for i in reversed(data[0].split()[-8:]):
                    typ, msg = box.fetch(i, "(RFC822)")
                    if typ != "OK":
                        continue
                    parsed = email.message_from_bytes(msg[0][1])
                    odbiorcy = " ".join(str(parsed.get(h) or "") for h in
                                        ("Delivered-To", "X-Original-To",
                                         "To", "Cc")).lower()
                    if ja not in odbiorcy:
                        continue
                    czesci = []
                    if parsed.is_multipart():
                        for part in parsed.walk():
                            if part.get_content_type() == "text/plain":
                                czesci.append((part.get_payload(decode=True) or b"")
                                              .decode("utf-8", "ignore"))
                    else:
                        czesci.append((parsed.get_payload(decode=True) or b"")
                                      .decode("utf-8", "ignore"))
                    kod = _extract("\n".join(czesci) + " "
                                   + (parsed.get("Subject") or ""))
                    if kod:
                        return kod
            return None
        finally:
            try:
                box.logout()
            except Exception:
                pass'''

# ------------------------------------------------------------- 9. pool_left
STARY_LEFT = '''def pool_left():
    """Wolne i uzywalne konta (z tokenem). Konta bez tokena nie sa liczone."""
    try:
        konta = _read_json(_pool_path())
    except Exception:
        return 0
    return sum(1 for a in konta if isinstance(a, dict)
               and not a.get("used_at") and not a.get("failed_at")
               and (not a.get("oauth") or _has_token(str(a.get("email", "")))))'''

NOWY_LEFT = '''def pool_left():
    """Wolne konta Gmail: nie martwe i pod limitem dziennym."""
    try:
        konta = _accounts_load()
    except Exception:
        return 0
    dead = _dead_set()
    return sum(1 for a in konta if a["email"].lower() not in dead
               and db.gmail_today(a["email"]) < config.MAX_PER_ACCOUNT_DAY)'''

# ------------------------------------------------------------------ 10. db.py
STARY_SCHEMA2 = ('CREATE TABLE IF NOT EXISTS alerts (tag TEXT PRIMARY KEY, msg TEXT, '
                 'at TEXT, active INTEGER DEFAULT 1);\n"""')
NOWY_SCHEMA2 = ('CREATE TABLE IF NOT EXISTS alerts (tag TEXT PRIMARY KEY, msg TEXT, '
                'at TEXT, active INTEGER DEFAULT 1);\n'
                'CREATE TABLE IF NOT EXISTS mail_use (\n'
                '  email TEXT NOT NULL, day TEXT NOT NULL, n INTEGER DEFAULT 0,\n'
                '  PRIMARY KEY (email, day));\n"""')

STARA_MIGR = '    _add_col(c, "targets_state", "hour_pref", "INTEGER")'
NOWA_MIGR = (STARA_MIGR + '\n'
             '    _add_col(c, "mail_store", "user", "TEXT")')

STARY_CRED = '''def save_mail_cred(email, provider, password=None, oauth=0, host=None,
                   account_id=None):
    until = (datetime.now(timezone.utc)
             + timedelta(days=config.MAIL_KEEPALIVE_DAYS)).isoformat()
    conn().execute(
        "INSERT INTO mail_store(email,provider,password,oauth,host,account_id,"
        "until,created_at) VALUES(?,?,?,?,?,?,?,?)"
        " ON CONFLICT(email) DO UPDATE SET provider=excluded.provider,"
        "password=COALESCE(excluded.password,password),"
        "oauth=COALESCE(excluded.oauth,oauth),host=COALESCE(excluded.host,host),"
        "account_id=COALESCE(excluded.account_id,account_id),"
        "until=excluded.until,dead_at=NULL",
        (email, provider, password, oauth, host, account_id, until, now()))
    conn().commit()'''

NOWY_CRED = '''def save_mail_cred(email, provider, password=None, oauth=0, host=None,
                   account_id=None, user=None):
    until = (datetime.now(timezone.utc)
             + timedelta(days=config.MAIL_KEEPALIVE_DAYS)).isoformat()
    conn().execute(
        "INSERT INTO mail_store(email,provider,password,oauth,host,account_id,"
        "user,until,created_at) VALUES(?,?,?,?,?,?,?,?,?)"
        " ON CONFLICT(email) DO UPDATE SET provider=excluded.provider,"
        "password=COALESCE(excluded.password,password),"
        "oauth=COALESCE(excluded.oauth,oauth),host=COALESCE(excluded.host,host),"
        "account_id=COALESCE(excluded.account_id,account_id),"
        "user=COALESCE(excluded.user,user),"
        "until=excluded.until,dead_at=NULL",
        (email, provider, password, oauth, host, account_id, user, until, now()))
    conn().commit()


def gmail_use(email):
    """Licznik aliasow zrobionych z danego konta w dobie UTC."""
    d = datetime.now(timezone.utc).date().isoformat()
    conn().execute("INSERT INTO mail_use(email,day,n) VALUES(?,?,1)"
                   " ON CONFLICT(email,day) DO UPDATE SET n=n+1",
                   (str(email).lower(), d))
    conn().commit()


def gmail_today(email):
    d = datetime.now(timezone.utc).date().isoformat()
    r = conn().execute("SELECT n FROM mail_use WHERE email=? AND day=?",
                       (str(email).lower(), d)).fetchone()
    return r["n"] if r else 0'''

STARY_FRESH = '''def assert_fresh(nr, ident, lease, window=5):
    pula = ident.get("mail_kind") == "pool"
    for w in conn().execute(
            "SELECT device_id, email_domain FROM identities"
            " WHERE target_nr=? AND state IN ('warm','used')", (nr,)):
        if w["device_id"] == ident["device"]["id"]:
            raise Stale("warm device " + ident["device"]["id"])
        if not pula and w["email_domain"] == ident.get("email_domain"):
            raise Stale("warm mail " + str(ident.get("email_domain")))
    for r in last_identities(nr, window):
        if r["asn"] == lease.asn:
            raise Stale("asn " + lease.asn)
        if r["device_id"] == ident["device"]["id"]:
            raise Stale("device " + ident["device"]["id"])
        if r["name"] == ident["name"]:
            raise Stale("name")
        if not pula and r["email_domain"] == ident["email_domain"]:
            raise Stale("mail " + ident["email_domain"])'''

NOWY_FRESH = '''def assert_fresh(nr, ident, lease, window=5):
    moj = str(ident.get("email") or "").lower()
    # gmail: unikalnosc po pelnym adresie, nie po domenie (wszystkie sa gmail.com)
    pula = ident.get("mail_kind") == "pool" or moj.endswith("@gmail.com")
    for w in conn().execute(
            "SELECT device_id, email, email_domain FROM identities"
            " WHERE target_nr=? AND state IN ('warm','used')", (nr,)):
        if w["device_id"] == ident["device"]["id"]:
            raise Stale("warm device " + ident["device"]["id"])
        if w["email"] and str(w["email"]).lower() == moj:
            raise Stale("warm mail " + moj)
        if not pula and w["email_domain"] == ident.get("email_domain"):
            raise Stale("warm mail " + str(ident.get("email_domain")))
    for r in last_identities(nr, window):
        if r["asn"] == lease.asn:
            raise Stale("asn " + lease.asn)
        if r["device_id"] == ident["device"]["id"]:
            raise Stale("device " + ident["device"]["id"])
        if r["name"] == ident["name"]:
            raise Stale("name")
        if not pula and r["email_domain"] == ident["email_domain"]:
            raise Stale("mail " + ident["email_domain"])'''

# --------------------------------------------------------------- 11. verify.py
STARY_KONTO = '''def _konto(adres):
    row = db.pick_mail_cred(adres)
    if row:
        return dict(row)'''

NOWY_KONTO = '''def _konto(adres):
    row = db.pick_mail_cred(adres)
    if row:
        return dict(row)
    if str(adres).lower().endswith("@gmail.com"):
        baza = str(adres).split("+", 1)[0].lower() + "@gmail.com"
        try:
            for a in mb._accounts_load():
                if a["email"].lower() == baza:
                    return {"email": adres, "user": baza,
                            "password": a["imap_password"],
                            "provider": "gmail", "host": "imap.gmail.com"}
        except Exception:
            pass'''

STARY_VLOGIN = '''    box = imaplib.IMAP4_SSL(acc.get("host") or mb._host_for(acc), 993, timeout=25)
    box.login(acc.get("user") or adres, acc.get("password") or acc.get("pass") or "")
    return box'''

NOWY_VLOGIN = '''    haslo = (acc.get("password") or acc.get("pass")
             or acc.get("imap_password") or "")
    box = imaplib.IMAP4_SSL(acc.get("host") or mb._host_for(acc), 993, timeout=25)
    box.login(acc.get("user") or adres, haslo.replace(" ", ""))
    return box'''

# ------------------------------------------------------------ 12. mailcheck.py
STARE_MC_KLUCZE = 'PASS_KEYS = ("app_pass", "app_password", "apppass", "password", "pass", "haslo")'
NOWE_MC_KLUCZE = ('PASS_KEYS = ("imap_password", "imap_pass", "imap", "app_pass",\n'
                  '             "app_password", "apppass", "password", "pass", "haslo")')

STARE_MC_READ = '''def read_entries():
    txt = ACC.read_text(encoding="utf-8-sig", errors="replace")
    txt = re.sub(r",(\\s*[}\\]])", r"\\1", txt)
    data = json.loads(txt)
    if isinstance(data, dict):
        for v in data.values():
            if isinstance(v, list):
                data = v
                break
    if not isinstance(data, list):
        return []
    out = []
    for it in data:
        if isinstance(it, dict):
            out.append(it)
        elif isinstance(it, str) and ":" in it:
            u, p = it.split(":", 1)
            out.append({"user": u.strip(), "pass": p.strip()})
    return out'''

NOWE_MC_READ = '''def read_entries():
    txt = ACC.read_text(encoding="utf-8-sig", errors="replace").strip()
    if txt[:1] in "[{":
        txt = re.sub(r",(\\s*[}\\]])", r"\\1", txt)
        data = json.loads(txt)
        if isinstance(data, dict):
            for v in data.values():
                if isinstance(v, list):
                    data = v
                    break
        if not isinstance(data, list):
            return []
        raw = data
    else:
        raw = [l for l in txt.splitlines()
               if l.strip() and not l.lstrip().startswith("#")]
    out = []
    for it in raw:
        if isinstance(it, dict):
            u = pick(it, USER_KEYS)[1]
            p = pick(it, PASS_KEYS)[1]
        elif isinstance(it, str) and ":" in it:
            u, p = it.split(":", 1)
        else:
            continue
        u = u.strip()
        if not u:
            continue
        if "@" not in u:
            u += "@gmail.com"
        out.append({"email": u, "imap_password": p.strip().replace(" ", "")})
    return out'''

STARE_MC_REC = '''        rec = {k: v for k, v in e.items() if k not in USER_KEYS + PASS_KEYS}
        rec["user"] = user
        rec["app_pass"] = pw'''

NOWE_MC_REC = '''        if "@" not in user:
            user += "@gmail.com"
        rec = {k: v for k, v in e.items() if k not in USER_KEYS + PASS_KEYS}
        rec["email"] = user
        rec["imap_password"] = pw.replace(" ", "")'''

# ------------------------------------------------------------ 13. scheduler.py
STARY_ALERT = '''            alerts.alert("mail_pool_" + str(prog),
                         "zostalo " + str(ile) + " kont w puli")'''
NOWY_ALERT = '''            alerts.alert("mail_pool_" + str(prog),
                         "zostalo " + str(ile) + " wolnych gmaili")'''

# ------------------------------------------------------------- 14. xoauth.py
STARE_XO = '''import asyncio
import json
import os
import time'''
NOWE_XO = '''import asyncio
import json
import os
import sys
import time'''

PLIKI = ("config.py", "mailbox.py", "db.py", "verify.py", "scheduler.py",
         "tools/mailcheck.py", "tools/xoauth.py")


def main():
    if not (ROOT / "mailbox.py").exists():
        raise SystemExit("uruchom z katalogu glownego repo")
    if not (ROOT / "data" / "gmail_accounts.json").exists():
        print("UWAGA: brak data/gmail_accounts.json - bot nie ruszy.")
        print("       Plik: [{\"email\": \"konto@gmail.com\", "
              "\"imap_password\": \"haslo aplikacji\"}]")
        print("       albo linie email:haslo (dopiszemy @gmail.com).")

    print("1) config.py - provider i limity")
    podmien("config.py", STARY_PROVIDER, NOWY_PROVIDER, "provider = gmail")
    podmien("config.py", STARE_KONTA, NOWE_KONTA, "limity gmaila")

    print("2) .env / .env.example")
    for plik in (".env", ".env.example"):
        env_klucz(plik, "MAIL_PROVIDER", "gmail")
        env_klucz(plik, "MAIL_MIX", "gmail:1")
        env_klucz(plik, "GMAIL_ACCOUNTS", "data/gmail_accounts.json")
        env_klucz(plik, "GMAIL_DEAD", "data/gmail_accounts.dead.json")
        env_klucz(plik, "MAX_PER_ACCOUNT_DAY", "2")
        env_klucz(plik, "MAIL_ALERT_AT", "5,2,0")

    print("3) mailbox.py - klucze")
    podmien("mailbox.py", STARE_KLUCZE, NOWE_KLUCZE, "PASS_KEYS imap_password")

    print("4) mailbox.py - loader, dead-lista, limit per konto")
    podmien("mailbox.py", STARE_SCIEZKI, NOWE_SCIEZKI, "helpery kont")
    podmien("mailbox.py", STARY_PICK, NOWY_PICK, "_accounts_pick")
    podmien("mailbox.py", STARY_LEFT, NOWY_LEFT, "pool_left")

    print("5) mailbox.py - tworzenie skrzynki z retry")
    podmien("mailbox.py", STARY_GMAIL, NOWY_GMAIL, "_gmail_create")

    print("6) mailbox.py - logowanie i odbior kodu")
    podmien("mailbox.py", STARY_LOGIN, NOWY_LOGIN, "_login")
    podmien("mailbox.py", STARY_CLEAR, NOWY_CLEAR, "_imap_check + spam")
    podmien("mailbox.py", STARY_FETCH, NOWY_FETCH, "_imap_fetch")

    print("7) db.py - kolumna user, licznik per konto, assert_fresh")
    podmien("db.py", STARY_SCHEMA2, NOWY_SCHEMA2, "tabela mail_use")
    podmien("db.py", STARA_MIGR, NOWA_MIGR, "kolumna mail_store.user")
    podmien("db.py", STARY_CRED, NOWY_CRED, "save_mail_cred + licznik")
    podmien("db.py", STARY_FRESH, NOWY_FRESH, "assert_fresh")

    print("8) verify.py - login bazowym adresem")
    podmien("verify.py", STARY_KONTO, NOWY_KONTO, "_konto fallback")
    podmien("verify.py", STARY_VLOGIN, NOWY_VLOGIN, "verify _login")

    print("9) tools/mailcheck.py - nowy format")
    podmien("tools/mailcheck.py", STARE_MC_KLUCZE, NOWE_MC_KLUCZE, "mailcheck klucze")
    podmien("tools/mailcheck.py", STARE_MC_READ, NOWE_MC_READ, "mailcheck loader")
    podmien("tools/mailcheck.py", STARE_MC_REC, NOWE_MC_REC, "mailcheck zapis")

    print("10) scheduler.py + tools/xoauth.py")
    podmien("scheduler.py", STARY_ALERT, NOWY_ALERT, "alert gmaili")
    podmien("tools/xoauth.py", STARE_XO, NOWE_XO, "import sys")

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
        print("config: MAIL_PROVIDER =", config.MAIL_PROVIDER,
              "| MAX_PER_ACCOUNT_DAY =", config.MAX_PER_ACCOUNT_DAY,
              "| MAX_GMAIL_DAY =", config.MAX_GMAIL_DAY)
        if config.MAX_GMAIL_DAY < config.MAX_PER_ACCOUNT_DAY:
            print("UWAGA: MAX_GMAIL_DAY mniejszy niz MAX_PER_ACCOUNT_DAY")
    except Exception as e:
        print("config: import padl", type(e).__name__, str(e)[:120])
    try:
        import mailbox as mb
        for n in ("_accounts_load", "_dead_set", "_accounts_mark_dead"):
            if not hasattr(mb, n):
                print("mailbox: BRAK", n)
                break
        else:
            print("mailbox: funkcje sa")
        konta = mb._accounts_load()
        print("konta w pliku:", len(konta),
              "| z haslem:", sum(1 for a in konta if a["imap_password"]),
              "| z domena:", sum(1 for a in konta if "@" in a["email"]))
        print("martwe:", len(mb._dead_set()), "| wolne:", mb.pool_left())
    except Exception as e:
        print("mailbox: import padl", type(e).__name__, str(e)[:140])
    print("\nDalej: python -m tools.mailcheck --fix")
    print("Potem: python -m tools.mailcheck  (same OK)")
    print("Potem: python -m tools.dryrun --nr 1")


if __name__ == "__main__":
    main()
