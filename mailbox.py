# -*- coding: utf-8 -*-
import asyncio, email, imaplib, json, os, random, re, secrets, string, time
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx

import alerts
import config
import db
import tools.xoauth as xoauth

TM_BASE = "https://api.mail.tm"
MS_BASE = "https://api.mailslurp.com"
ALPHABET = string.ascii_lowercase + string.digits
LOCK_DAYS = 3

USER_KEYS = ("email", "user", "login", "username", "mail", "adres")
PASS_KEYS = ("imap_password", "imap_pass", "imap", "pass", "password",
             "haslo", "hasło", "pwd", "app_pass", "app_password",
             "haslo_aplikacji")

HOSTS = {"outlook.com": "imap.outlook.com", "hotmail.com": "imap.outlook.com",
         "live.com": "imap.outlook.com", "msn.com": "imap.outlook.com",
         "gmail.com": "imap.gmail.com", "googlemail.com": "imap.gmail.com"}

CODE_RE = re.compile(r"(?:code|kod|verification|bestätig|kód)[^0-9]{0,60}(\d{4,8})", re.I)
FOUR_RE = re.compile(r"(?:code|kod|verification|bestätig|kód)[^0-9]{0,40}(\d{4})(?!\d)", re.I)
SIX_RE = re.compile(r"(?<!\d)(\d{6})(?!\d)")
BARE_RE = re.compile(r"\b(\d{4,8})\b")


class MailTimeout(Exception):
    pass


class MailPoolEmpty(Exception):
    pass


def _clean(html):
    body = re.sub(r"<[^>]+>", " ", html or "")
    return re.sub(r"\s+", " ", body)


def _extract(text):
    """Kod z maila: skleja cyfry rozbite spacja, woli cztery cyfry przy 'code'."""
    t = re.sub(r"(?<=\d)[\s\u00a0](?=\d)", "", text or "")
    m = FOUR_RE.search(t)
    if m:
        return m.group(1)
    m = CODE_RE.search(t)
    if m:
        return m.group(1)
    m = SIX_RE.search(t)
    if m:
        return m.group(1)
    best = None
    for m in BARE_RE.finditer(t):
        v = m.group(1)
        if len(v) == 4 and 1900 <= int(v) <= 2100:
            continue
        if best is None or len(v) > len(best):
            best = v
    return best


def _alias(base):
    if "@" not in base:
        return base
    local, dom = base.split("@", 1)
    if "+" not in local:
        local += "+" + "".join(secrets.choice(ALPHABET) for _ in range(8))
    return local + "@" + dom


def _baza(adres):
    """Adres bez plus-aliasu."""
    a = str(adres or "").lower()
    if "@" not in a:
        return a
    local, dom = a.split("@", 1)
    return local.split("+", 1)[0] + "@" + dom


def _local_from(name):
    if not name:
        return _rand_local(12)
    baza = unicodedata.normalize("NFKD", name.lower())
    baza = "".join(c for c in baza if not unicodedata.combining(c))
    baza = re.sub(r"[^a-z0-9]+", ".", baza).strip(".")
    if not baza:
        return _rand_local(12)
    return baza + str(secrets.randbelow(90) + 10)


def _rand_local(n=12):
    return "".join(secrets.choice(ALPHABET) for _ in range(n))


def _zapis(path, dane):
    p = Path(path)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(dane, ensure_ascii=False, indent=2), "utf-8")
    os.replace(tmp, p)


def _read_json(path):
    txt = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    txt = re.sub(r",(\s*[}\]])", r"\1", txt)
    try:
        data = json.loads(txt)
    except json.JSONDecodeError:
        time.sleep(0.3)
        txt = Path(path).read_text(encoding="utf-8-sig", errors="replace")
        txt = re.sub(r",(\s*[}\]])", r"\1", txt)
        data = json.loads(txt)
    if isinstance(data, dict):
        for v in data.values():
            if isinstance(v, list):
                return v
        return []
    return data if isinstance(data, list) else []


def _pick(d, keys):
    for k in keys:
        v = d.get(k)
        if isinstance(v, str) and v.strip():
            return k, v.strip()
    low = {str(k).lower(): k for k in d}
    for k in keys:
        real = low.get(k)
        if real is not None:
            v = d.get(real)
            if isinstance(v, str) and v.strip():
                return real, v.strip()
    return None, ""


def _accounts_path():
    return Path(getattr(config, "GMAIL_ACCOUNTS", "data/gmail_accounts.json"))


def _pool_path():
    return Path(getattr(config, "MAIL_POOL", "data/mail_accounts.json"))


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


_TOK = {"mt": None, "klucze": set()}


def _has_token(adres):
    """Czy konto ma zapisany token. Cache po mtime, zeby nie czytac pliku w petli."""
    try:
        mt = xoauth.STORE.stat().st_mtime
    except Exception:
        return False
    if _TOK["mt"] != mt:
        try:
            baza = json.loads(xoauth.STORE.read_text("utf-8") or "{}")
        except Exception:
            baza = {}
        _TOK["klucze"] = {str(k).lower() for k in baza}
        _TOK["mt"] = mt
    return adres.lower() in _TOK["klucze"]


def _host_for(acc):
    h = (acc.get("host") or "").strip()
    if h:
        return h
    dom = str(acc.get("email", "")).split("@")[-1].lower()
    return HOSTS.get(dom, "imap." + dom)


def _pool_ma_domene(bad):
    """Czy pula ma jeszcze nieużyte konto. Domena nie wyklucza puli."""
    path = _pool_path()
    if not path.exists():
        return False
    try:
        konta = _read_json(path)
    except Exception:
        return False
    bad = {str(d).lower() for d in bad}
    for a in konta:
        if not isinstance(a, dict):
            continue
        if a.get("used_at") or a.get("failed_at"):
            continue
        if a.get("oauth"):
            if _has_token(str(a.get("email", ""))):
                return True
            continue
        if str(a.get("email", "")).split("@")[-1].lower() not in bad:
            return True
    return False


def _pool_pick(forbidden=()):
    path = _pool_path()
    if not path.exists():
        raise MailPoolEmpty("brak pliku puli maili: " + str(path))
    konta = [a for a in _read_json(path) if isinstance(a, dict)]
    wolne = [a for a in konta if not a.get("used_at") and not a.get("failed_at")]
    wolne = [a for a in wolne if not a.get("oauth") or _has_token(a.get("email", ""))]
    if not wolne:
        alerts.alert("mail_pool_0", "pula maili wyczerpana")
        raise MailPoolEmpty("pula maili wyczerpana")
    bad = {d.lower() for d in forbidden}
    swieze = [a for a in wolne if a.get("oauth")
              or str(a.get("email", "")).split("@")[-1].lower() not in bad]
    return (swieze or wolne)[0]


def pool_left():
    """Wolne konta Gmail: nie martwe i pod limitem dziennym."""
    try:
        konta = _accounts_load()
    except Exception:
        return 0
    dead = _dead_set()
    return sum(1 for a in konta if a["email"].lower() not in dead
               and db.gmail_today(a["email"]) < config.MAX_PER_ACCOUNT_DAY)


def _pool_mark(acc, pole):
    path = _pool_path()
    for _ in range(3):
        konta = _read_json(path)
        for a in konta:
            if a.get("email") == acc.get("email"):
                a[pole] = datetime.now(timezone.utc).isoformat()
        try:
            _zapis(path, konta)
            return
        except Exception:
            time.sleep(0.2)


class Mailbox:
    def __init__(self, proxy=None, name=None):
        self.proxy = proxy
        self.name = name
        self.address = None
        self._pwd = None
        self._cred = None
        self._host = None
        self._oauth = False
        self._got_code = False
        self.provider = config.MAIL_PROVIDER
        self.inbox_id = None
        self._seen = set()
        if self.provider == "mailslurp":
            self.client = httpx.AsyncClient(
                base_url=MS_BASE, timeout=25,
                headers={"x-api-key": config.MAILSLURP_KEY})
        else:
            self.client = httpx.AsyncClient(
                base_url=TM_BASE, timeout=25, proxy=proxy,
                headers={"User-Agent": "Mozilla/5.0"})

    def _pick_kind(self, forbidden):
        mix = getattr(config, "MAIL_MIX", "pool:3,gmail:1")
        pary = []
        for cz in str(mix).split(","):
            if ":" not in cz:
                continue
            k, w = cz.split(":", 1)
            try:
                w = int(w)
            except ValueError:
                continue
            if k.strip() and w > 0:
                pary.append((k.strip(), w))
        if not pary:
            return "pool"

        bad = {d.lower() for d in forbidden}
        limit = int(getattr(config, "MAX_GMAIL_DAY", 0) or 0)
        if limit:
            try:
                if db.provider_today("gmail") >= limit:
                    bad.add("gmail.com")
            except Exception:
                pass

        dobre = []
        for k, w in pary:
            if k == "gmail" and "gmail.com" in bad:
                continue
            if k == "pool" and not _pool_ma_domene(bad):
                continue
            dobre.append((k, w))
        if not dobre:
            dobre = pary
        return random.choices([k for k, _ in dobre],
                              weights=[w for _, w in dobre])[0]

    async def create(self, forbidden=()):
        if self.provider == "mix":
            self.provider = self._pick_kind(forbidden)
        if self.provider == "pool":
            return await self._pool_create(forbidden)
        if self.provider == "gmail":
            return await self._gmail_create(forbidden)
        if self.provider == "manual":
            base = config.GMAIL_USER or config.MAIL_FIXED_EMAIL
            if not base:
                raise SystemExit("manual: ustaw GMAIL_USER albo MAIL_FIXED_EMAIL")
            self.address = _alias(base)
            return self.address
        if self.provider == "mailslurp":
            return await self._ms_create()
        return await self._tm_create(forbidden=forbidden)

    async def _pool_create(self, forbidden, attempt=0):
        acc = _pool_pick(forbidden)
        user, pw = _pick(acc, USER_KEYS)[1], _pick(acc, PASS_KEYS)[1]
        self.address = acc.get("email") or user
        self._host = _host_for(acc)
        self._cred = (user, pw)
        self._oauth = bool(acc.get("oauth"))
        try:
            await asyncio.to_thread(self._imap_clear)
        except Exception as e:
            _pool_mark(acc, "failed_at")
            print("   [pool] pomijam konto", self.address,
                  type(e).__name__, str(e)[:80])
            if attempt < 8:
                return await self._pool_create(forbidden, attempt + 1)
            raise
        _pool_mark(acc, "used_at")
        db.save_mail_cred(self.address, "pool", password=pw,
                          oauth=1 if self._oauth else 0, host=self._host)
        return self.address

    async def _gmail_create(self, forbidden, attempt=0):
        if db.provider_today("gmail") >= config.MAX_GMAIL_DAY:
            raise MailPoolEmpty("dzienny limit gmail: "
                                + str(config.MAX_GMAIL_DAY))
        acc = self._accounts_pick(forbidden)
        user, pw = acc["email"], acc["imap_password"]
        self.address = user if getattr(config, "GMAIL_NO_ALIAS", False) \
            else _alias(user)
        self._host = "imap.gmail.com"
        self._cred = (user, pw)
        self._oauth = False
        try:
            await asyncio.to_thread(self._imap_check)
        except imaplib.IMAP4.error as e:
            tekst = str(e).upper()
            if "AUTHENTICATIONFAILED" in tekst or "INVALID CREDENTIALS" in tekst:
                _accounts_mark_dead(user, "AUTH " + str(e)[:80])
                print("   [gmail] martwe konto", user, str(e)[:80])
            else:
                print("   [gmail] imap przejsciowy", str(e)[:80])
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
        return self.address

    def _accounts_pick(self, forbidden=()):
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
        return wybor

    async def _ms_create(self):
        local = _rand_local(10)
        r = await self.client.post("/inboxes", json={"name": "tp-" + local})
        r.raise_for_status()
        data = r.json()
        self.inbox_id = data["id"]
        self.address = data["emailAddress"]
        return self.address

    async def _tm_create(self, attempts=6, forbidden=()):
        for _ in range(attempts):
            r = await self.client.get("/domains")
            r.raise_for_status()
            domains = [d["domain"] for d in r.json()["hydra:member"]]
            domains = [d for d in domains if d.lower() not in forbidden] or domains
            addr = _local_from(self.name) + "@" + secrets.choice(domains)
            pwd = secrets.token_urlsafe(18)
            r = await self.client.post("/accounts", json={"address": addr, "password": pwd})
            if r.status_code in (200, 201):
                self.address, self._pwd = addr, pwd
                await self._tm_auth()
                db.save_mail_cred(addr, "mailtm", password=pwd)
                self._zapisz_live()
                return addr
            if r.status_code == 422:
                continue
            r.raise_for_status()
            await asyncio.sleep(1)
        raise RuntimeError("nie udalo sie utworzyc skrzynki")

    async def _tm_auth(self):
        r = await self.client.post("/token",
                                   json={"address": self.address, "password": self._pwd})
        r.raise_for_status()
        self.client.headers["Authorization"] = "Bearer " + r.json()["token"]

    def _login(self):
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
        return box

    def _imap_clear(self):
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
                pass

    def _imap_check(self):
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
        return out or ['"[Gmail]/Spam"']

    def _foldery(self, box):
        if "gmail" in (self._host or "").lower():
            return ["INBOX"] + self._spam_foldery(box)
        return ["INBOX", '"Junk Email"', '"Junk"']

    def _ids(self, box, zapytanie):
        try:
            typ, dane = box.search(None, zapytanie)
        except Exception as e:
            print("   [imap] search", zapytanie, type(e).__name__, str(e)[:60])
            return []
        if typ != "OK" or not dane or not dane[0]:
            return []
        return dane[0].split()

    def _imap_fetch(self):
        box = self._login()
        ja = str(self.address).lower()
        baza = _baza(self.address)
        try:
            for folder in self._foldery(box):
                try:
                    typ, _ = box.select(folder)
                except Exception:
                    continue
                if typ != "OK":
                    continue
                data = (datetime.now(timezone.utc)
                        - timedelta(days=1)).strftime("%d-%b-%Y")
                ids = self._ids(box, '(FROM "trustpilot" SINCE ' + data + ')')
                if not ids:
                    ids = self._ids(box, "UNSEEN")
                if not ids:
                    continue
                for i in reversed(ids[-8:]):
                    typ, msg = box.fetch(i, "(RFC822)")
                    if typ != "OK":
                        continue
                    parsed = email.message_from_bytes(msg[0][1])
                    odbiorcy = " ".join(str(parsed.get(h) or "") for h in
                                        ("Delivered-To", "X-Original-To",
                                         "To", "Cc")).lower()
                    if ja not in odbiorcy and baza not in odbiorcy:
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
                    import email.utils as _eu
                    try:
                        wyslano = _eu.parsedate_to_datetime(
                            parsed.get("Date") or "")
                        if (datetime.now(timezone.utc)
                                - wyslano).total_seconds() > 1200:
                            continue
                    except Exception:
                        pass
                    temat = parsed.get("Subject") or ""
                    mt = re.search(r"(?:code|kod)\D{0,12}(\d{4})(?!\d)",
                                   temat, re.I)
                    kod = ""
                    if mt:
                        kod = mt.group(1)
                    elif any(k in temat.lower()
                             for k in ("log in", "zaloguj", "anmeld")):
                        kod = _extract("\n".join(czesci) + " " + temat)
                    else:
                        continue
                    if kod:
                        print("   [imap] mail:", (parsed.get("Subject") or "?")[:70],
                              "->", kod)
                        try:
                            box.store(i, "+FLAGS", "\\Seen")
                        except Exception:
                            pass
                        return kod
            return None
        finally:
            try:
                box.logout()
            except Exception:
                pass

    def _imap_poll(self, timeout, interval):
        """Jeden watek, wlasna petla - mniej przebudzen event loopu na Windows."""
        koniec = time.monotonic() + timeout
        while time.monotonic() < koniec:
            try:
                kod = self._imap_fetch()
            except Exception as e:
                print("   [imap] fetch", type(e).__name__, str(e)[:90])
                kod = None
            if kod:
                return kod
            time.sleep(interval)
        print("   [imap] brak kodu")
        return None

    async def _imap_wait(self, timeout=180, interval=4.0):
        kod = await asyncio.to_thread(self._imap_poll, timeout, interval)
        if not kod:
            raise MailTimeout("brak kodu")
        return kod

    async def wait_code(self, timeout=180, interval=4.0):
        if self.provider == "manual":
            return (await asyncio.to_thread(input, "kod z maila: ")).strip()
        if self.provider in ("pool", "gmail"):
            kod = await self._imap_wait(timeout=timeout, interval=interval)
            self._got_code = True
            return kod
        deadline = asyncio.get_event_loop().time() + timeout
        while asyncio.get_event_loop().time() < deadline:
            try:
                kod = await self._check()
            except Exception:
                kod = None
            if kod:
                self._got_code = True
                return kod
            await asyncio.sleep(interval)
        raise MailTimeout("brak kodu")

    async def _check(self):
        if self.provider == "mailslurp":
            r = await self.client.get("/emails",
                                      params={"inboxId": self.inbox_id, "size": 5})
            if r.status_code != 200:
                return None
            for m in r.json().get("content", []):
                if m["id"] in self._seen:
                    continue
                self._seen.add(m["id"])
                full = await self.client.get("/emails/" + m["id"])
                if full.status_code != 200:
                    continue
                body = full.json()
                return _extract(_clean(body.get("body")) + " "
                                + (body.get("subject") or ""))
            return None

        r = await self.client.get("/messages")
        if r.status_code != 200:
            return None
        for m in r.json().get("hydra:member", []):
            if m["id"] in self._seen:
                continue
            self._seen.add(m["id"])
            full = await self.client.get("/messages/" + m["id"])
            if full.status_code != 200:
                continue
            body = full.json()
            kod = _extract(_clean(" ".join(body.get("html") or [])) + " "
                           + (body.get("text") or ""))
            if kod:
                return kod
        return None

    def _zapisz_live(self):
        try:
            p = Path(config.LIVE_MAILBOXES)
            p.parent.mkdir(parents=True, exist_ok=True)
            try:
                rows = json.loads(p.read_text("utf-8"))
            except Exception:
                rows = []
            until = (datetime.now(timezone.utc)
                     + timedelta(days=config.MAIL_KEEPALIVE_DAYS)).isoformat()
            rows = [r for r in rows if r.get("address") != self.address]
            rows.append({"address": self.address, "password": self._pwd,
                         "provider": "mailtm", "until": until})
            _zapis(p, rows)
        except Exception:
            pass

    async def close(self):
        try:
            if self.provider == "pool" and self.address and not self._got_code:
                _pool_mark({"email": self.address}, "failed_at")
        except Exception:
            pass
        try:
            if self.provider == "mailslurp" and self.inbox_id:
                await self.client.delete("/inboxes/" + self.inbox_id)
        except Exception:
            pass
        try:
            await self.client.aclose()
        except Exception:
            pass


def release(email):
    path = _pool_path()
    if not path.exists():
        return
    konta = _read_json(path)
    for a in konta:
        if str(a.get("email", "")).lower() == email.lower():
            a.pop("used_at", None)
            a.pop("failed_at", None)
    path.write_text(json.dumps(konta, ensure_ascii=False, indent=2), "utf-8")
