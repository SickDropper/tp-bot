# -*- coding: utf-8 -*-
import asyncio, email, imaplib, json, re, secrets, string
from datetime import date, datetime, timezone
from pathlib import Path

import httpx

import config
import db
import tools.xoauth as xoauth

TM_BASE = "https://api.mail.tm"
MS_BASE = "https://api.mailslurp.com"
ALPHABET = string.ascii_lowercase + string.digits
LOCK_DAYS = 3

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


def _pool_path():
    return Path(config.MAIL_POOL)


def _has_token(email):
    try:
        baza = json.loads(xoauth.STORE.read_text("utf-8"))
    except Exception:
        return False
    return email.lower() in baza


def _pool_pick(forbidden=()):
    path = _pool_path()
    if not path.exists():
        raise SystemExit("brak pliku puli maili: " + str(path))
    konta = json.loads(path.read_text("utf-8"))
    wolne = [a for a in konta if not a.get("used_at") and not a.get("failed_at")]
    wolne = [a for a in wolne if not a.get("oauth") or _has_token(a["email"])]
    if not wolne:
        raise MailPoolEmpty("pula maili wyczerpana")
    filtr = [a for a in wolne
             if a["email"].split("@", 1)[1].lower() not in forbidden]
    return (filtr or wolne)[0]


def _pool_mark(acc, pole):
    path = _pool_path()
    konta = json.loads(path.read_text("utf-8"))
    for a in konta:
        if a["email"] == acc["email"]:
            a[pole] = datetime.now(timezone.utc).isoformat()
    path.write_text(json.dumps(konta, ensure_ascii=False, indent=2), "utf-8")


class Mailbox:
    def __init__(self, proxy=None):
        self.proxy = proxy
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
        dost = [k for k, w in config.MAIL_WEIGHTS.items() if w > 0]
        if not dost:
            raise SystemExit("MAIL_MIX pusty")
        if "gmail" in dost and (db.provider_today("gmail") >= config.MAX_GMAIL_DAY
                                or "gmail.com" in forbidden):
            dost = [k for k in dost if k != "gmail"] or dost
        wagi = [config.MAIL_WEIGHTS[k] for k in dost]
        return secrets.choices(dost, weights=wagi)[0]

    async def create(self, forbidden=()):
        if self.provider == "mix":
            self.provider = self._pick_kind(forbidden)
        if self.provider == "pool":
            acc = _pool_pick(forbidden)
            self.address = acc["email"]
            self._host = acc["host"]
            self._cred = (acc["email"], acc["pass"])
            self._oauth = bool(acc.get("oauth"))
            _pool_mark(acc, "used_at")
            await asyncio.to_thread(self._imap_clear)
            return self.address
        if self.provider == "gmail":
            user, pwd = self._pick_account()
            self._cred = (user, pwd)
            self._host = "imap.gmail.com"
            await asyncio.to_thread(self._imap_clear)
            self.address = _alias(user)
            return self.address
        if self.provider == "manual":
            base = config.GMAIL_USER or config.MAIL_FIXED_EMAIL
            if not base:
                raise SystemExit("manual: ustaw GMAIL_USER albo MAIL_FIXED_EMAIL")
            self.address = _alias(base)
            return self.address
        if self.provider == "mailslurp":
            return await self._ms_create()
        return await self._tm_create(forbidden=forbidden)

    def _pick_account(self):
        path = Path(config.GMAIL_ACCOUNTS)
        if not path.exists():
            raise SystemExit("brak pliku kont Gmail: " + str(path))
        acc = json.loads(path.read_text("utf-8"))
        if not acc:
            raise SystemExit("plik kont Gmail jest pusty")
        today = date.today()
        wolne = []
        for a in acc:
            try:
                d = date.fromisoformat(a.get("last_used") or "")
            except ValueError:
                wolne.append(a)
                continue
            if (today - d).days >= LOCK_DAYS:
                wolne.append(a)
        wybor = secrets.choice(wolne or acc)
        wybor["last_used"] = today.isoformat()
        path.write_text(json.dumps(acc, ensure_ascii=False, indent=2), "utf-8")
        return wybor["user"], wybor["pass"]

    async def _ms_create(self):
        local = "".join(secrets.choice(ALPHABET) for _ in range(10))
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
            local = "".join(secrets.choice(ALPHABET) for _ in range(12))
            addr = local + "@" + secrets.choice(domains)
            pwd = secrets.token_urlsafe(18)
            r = await self.client.post("/accounts", json={"address": addr, "password": pwd})
            if r.status_code in (200, 201):
                self.address, self._pwd = addr, pwd
                await self._tm_auth()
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
            box = imaplib.IMAP4_SSL(self._host, 993, timeout=20)
            box.login(*self._cred)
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
            for folder in ("INBOX", "Junk", "Junk Email"):
                typ, _ = box.select(folder)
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
    konta = json.loads(path.read_text("utf-8"))
    for a in konta:
        if a["email"].lower() == email.lower():
            a.pop("used_at", None)
            a.pop("failed_at", None)
    path.write_text(json.dumps(konta, ensure_ascii=False, indent=2), "utf-8")
