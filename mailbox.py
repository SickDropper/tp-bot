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
PASS_KEYS = ("pass", "password", "haslo", "hasło", "pwd", "app_pass",
             "app_password", "haslo_aplikacji")

HOSTS = {"outlook.com": "imap.outlook.com", "hotmail.com": "imap.outlook.com",
         "live.com": "imap.outlook.com", "msn.com": "imap.outlook.com",
         "gmail.com": "imap.gmail.com", "googlemail.com": "imap.gmail.com"}

CODE_RE = re.compile(r"(?:code|kod|verification|bestätig|kód)[^0-9]{0,60}(\d{4,8})", re.I)
BARE_RE = re.compile(r"\b(\d{4,8})\b")


class MailTimeout(Exception):
    pass


class MailPoolEmpty(Exception):
    pass


def _clean(html):
    body = re.sub(r"<[^>]+>", " ", html or "")
    return re.sub(r"\s+", " ", body)


def _extract(text):
    m = CODE_RE.search(text)
    if m:
        return m.group(1)
    best = None
    for m in BARE_RE.finditer(text):
        if best is None or len(m.group(1)) > len(best):
            best = m.group(1)
    return best


def _alias(base):
    if "@" not in base:
        return base
    local, dom = base.split("@", 1)
    if "+" not in local:
        local += "+" + "".join(secrets.choice(ALPHABET) for _ in range(8))
    return local + "@" + dom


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
    txt = re.sub(r",(\s*[}\]]\s*)", r"\1", txt)
    try:
        data = json.loads(txt)
    except json.JSONDecodeError:
        time.sleep(0.3)
        txt = Path(path).read_text(encoding="utf-8-sig", errors="replace")
        txt = re.sub(r",(\s*[}\]]\s*)", r"\1", txt)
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
            # konto OAuth: domena nie wyklucza puli, liczy sie tylko token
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
    # konta OAuth nie podlegaja filtrowi domenowemu - wszystkie sa na outlook.com
    swieze = [a for a in wolne if a.get("oauth")
              or str(a.get("email", "")).split("@")[-1].lower() not in bad]
    return (swieze or wolne)[0]


def pool_left():
    """Wolne i uzywalne konta (z tokenem). Konta bez tokena nie sa liczone."""
    try:
        konta = _read_json(_pool_path())
    except Exception:
        return 0
    return sum(1 for a in konta if isinstance(a, dict)
               and not a.get("used_at") and not a.get("failed_at")
               and (not a.get("oauth") or _has_token(str(a.get("email", "")))))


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
            # konto nieuzywalne (brak/odrzucony token, zle haslo): oznacz i wez nastepne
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

    async def _gmail_create(self, forbidden):
        acc = self._accounts_pick(forbidden)
        user, pw = _pick(acc, USER_KEYS)[1], _pick(acc, PASS_KEYS)[1]
        if not user or not pw:
            raise RuntimeError("konto gmail bez loginu/hasla w pliku: "
                               + str(acc.get("email") or acc.get("user")))
        self.address = _alias(user)
        self._host = "imap.gmail.com"
        self._cred = (user, pw)
        db.save_mail_cred(self.address, "gmail", password=pw, host=self._host)
        await asyncio.to_thread(self._imap_clear)

    def _accounts_pick(self, forbidden=()):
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

    def _imap_fetch(self):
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
                pass

    async def _imap_wait(self, timeout=180, interval=3.0):
        deadline = asyncio.get_event_loop().time() + timeout
        while asyncio.get_event_loop().time() < deadline:
            try:
                kod = await asyncio.to_thread(self._imap_fetch)
            except Exception:
                kod = None
            if kod:
                return kod
            await asyncio.sleep(interval)
        raise MailTimeout("brak kodu")

    async def wait_code(self, timeout=180, interval=4.0):
        if self.provider == "manual":
            return (await asyncio.to_thread(input, "kod z maila: ")).strip()
        if self.provider in ("pool", "gmail"):
            kod = await self._imap_wait(timeout=timeout)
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
