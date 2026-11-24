# -*- coding: utf-8 -*-
import asyncio, email, imaplib, json, re, secrets, string
from datetime import date
from pathlib import Path

import httpx

import config

TM_BASE = "https://api.mail.tm"
MS_BASE = "https://api.mailslurp.com"
ALPHABET = string.ascii_lowercase + string.digits
ACCOUNTS = Path("data/gmail_accounts.json")
LOCK_DAYS = 3

CODE_RE = re.compile(r"(?:code|kod|verification|bestätig|kód)[^0-9]{0,60}(\d{4})", re.I)
BARE_RE = re.compile(r"\b(\d{4})\b")


class MailTimeout(Exception):
    pass


def _clean(html):
    body = re.sub(r"<[^>]+>", " ", html or "")
    return re.sub(r"\s+", " ", body)


def _extract(text):
    m = CODE_RE.search(text)
    if m:
        return m.group(1)
    m = BARE_RE.search(text)
    return m.group(1) if m else None


def _alias(base):
    if "@" not in base:
        return base
    local, dom = base.split("@", 1)
    if "+" not in local:
        local += "+" + "".join(secrets.choice(ALPHABET) for _ in range(8))
    return local + "@" + dom


class Mailbox:
    def __init__(self, proxy=None):
        self.proxy = proxy
        self.address = None
        self._pwd = None
        self._cred = None
        self.provider = config.MAIL_PROVIDER
        self.inbox_id = None
        self._seen = set()
        if self.provider == "mailslurp":
            self.client = httpx.AsyncClient(
                base_url=MS_BASE, timeout=25,
                headers={"x-api-key": getattr(config, "MAILSLURP_KEY", "")},
            )
        else:
            self.client = httpx.AsyncClient(
                base_url=TM_BASE, timeout=25, proxy=proxy,
                headers={"User-Agent": "Mozilla/5.0"},
            )

    def _pick_account(self):
        acc = json.loads(ACCOUNTS.read_text("utf-8"))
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
        ACCOUNTS.write_text(json.dumps(acc, ensure_ascii=False, indent=2), "utf-8")
        return wybor["user"], wybor["pass"]

    async def create(self, forbidden=()):
        if self.provider == "gmail":
            user, pwd = self._pick_account()
            self._cred = (user, pwd)
            await asyncio.to_thread(self._gmail_clear)
            self.address = _alias(user)
            return self.address
        if self.provider == "manual":
            self.address = _alias(config.GMAIL_USER or config.MAIL_FIXED_EMAIL)
            return self.address
        if self.provider == "mailslurp":
            return await self._ms_create()
        return await self._tm_create(forbidden=forbidden)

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
            domains = [d for d in domains if d not in forbidden] or domains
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

    def _gmail_login(self):
        user, pwd = self._cred
        box = imaplib.IMAP4_SSL("imap.gmail.com")
        box.login(user, pwd)
        box.select("INBOX")
        return box

    def _gmail_clear(self):
        box = self._gmail_login()
        try:
            typ, data = box.search(None, "UNSEEN", "FROM", "trustpilot")
            ids = data[0].split()
            if ids:
                box.store(b",".join(ids), "+FLAGS", "\\Seen")
        finally:
            try:
                box.logout()
            except Exception:
                pass

    def _gmail_fetch(self):
        box = self._gmail_login()
        try:
            typ, data = box.search(None, "UNSEEN", "FROM", "trustpilot")
            ids = data[0].split()
            for i in reversed(ids[-5:]):
                typ, msg = box.fetch(i, "(RFC822)")
                if typ != "OK":
                    continue
                parsed = email.message_from_bytes(msg[0][1])
                parts = []
                if parsed.is_multipart():
                    for part in parsed.walk():
                        if part.get_content_type() == "text/plain":
                            payload = part.get_payload(decode=True) or b""
                            parts.append(payload.decode("utf-8", "ignore"))
                else:
                    payload = parsed.get_payload(decode=True) or b""
                    parts.append(payload.decode("utf-8", "ignore"))
                code = _extract("\n".join(parts) + " " + (parsed.get("Subject") or ""))
                if code:
                    return code
            return None
        finally:
            try:
                box.logout()
            except Exception:
                pass

    async def _gmail_wait(self, timeout=180, interval=2.0):
        deadline = asyncio.get_event_loop().time() + timeout
        while asyncio.get_event_loop().time() < deadline:
            try:
                code = await asyncio.to_thread(self._gmail_fetch)
            except Exception:
                code = None
            if code:
                return code
            await asyncio.sleep(interval)
        raise MailTimeout("brak kodu")

    async def wait_code(self, timeout=180, interval=4.0):
        if self.provider == "manual":
            return (await asyncio.to_thread(input, "kod z maila: ")).strip()
        if self.provider == "gmail":
            return await self._gmail_wait(timeout=timeout, interval=2.0)
        deadline = asyncio.get_event_loop().time() + timeout
        while asyncio.get_event_loop().time() < deadline:
            try:
                code = await self._check()
            except Exception:
                code = None
            if code:
                return code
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
                return _extract(_clean(body.get("body")) + " " + (body.get("subject") or ""))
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
            text = _clean(" ".join(body.get("html") or [])) + " " + (body.get("text") or "")
            return _extract(text)
        return None

    async def close(self):
        try:
            if self.provider == "mailslurp" and self.inbox_id:
                await self.client.delete("/inboxes/" + self.inbox_id)
        except Exception:
            pass
