# -*- coding: utf-8 -*-
"""Potwierdzanie opinii linkiem z maila Trustpilot, w profilu konta."""
import asyncio
import email
import imaplib
import json
import random
import re

import httpx

import browser, config, db, identity, mailbox as mb
import tools.xoauth as xoauth

LINK_RE = re.compile(r"https?://[^\s\"'<>]{20,200}")
KLUCZE = ("confirm", "verify", "verification", "potwierdz", "bestatig",
          "bestaetig", "confirmation")
SUKCES = ("confirmed", "potwierdzon", "dziękujemy", "thank", "verified",
          "bestätigt", "bestatigt", "opinia została")
TM = "https://api.mail.tm"
MAX_PROB = 8


def _konto(adres):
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
            pass
    try:
        for a in mb._read_json(mb._pool_path()):
            if str(a.get("email", "")).lower() == adres.lower():
                a = dict(a)
                a.setdefault("provider", "pool")
                return a
    except Exception:
        pass
    return None


def _login(adres, acc):
    if acc.get("oauth"):
        tok = asyncio.run(xoauth.token(adres))
        host = acc.get("host") or mb._host_for(acc)
        box = imaplib.IMAP4_SSL(host, 993, timeout=25)
        box.authenticate("XOAUTH2", lambda _: (
            "user=" + adres + "\x01auth=Bearer " + tok + "\x01\x01").encode())
        return box
    haslo = (acc.get("password") or acc.get("pass")
             or acc.get("imap_password") or "")
    box = imaplib.IMAP4_SSL(acc.get("host") or mb._host_for(acc), 993, timeout=25)
    box.login(acc.get("user") or adres, haslo.replace(" ", ""))
    return box


def _tekst(msg):
    czesci = []
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() in ("text/plain", "text/html"):
                czesci.append((part.get_payload(decode=True) or b"")
                              .decode("utf-8", "ignore"))
    else:
        czesci.append((msg.get_payload(decode=True) or b"").decode("utf-8", "ignore"))
    return "\n".join(czesci)


def _linki_imap(adres, acc):
    box = _login(adres, acc)
    out = []
    try:
        for folder in ("INBOX", '"Junk"', '"Spam"', '"Archive"'):
            try:
                typ, _ = box.select(folder)
            except Exception:
                continue
            if typ != "OK":
                continue
            typ, dane = box.search(None, '(FROM "trustpilot")')
            if typ != "OK" or not dane[0]:
                continue
            for i in reversed(dane[0].split()[-8:]):
                typ, msg = box.fetch(i, "(RFC822)")
                if typ != "OK":
                    continue
                tekst = _tekst(email.message_from_bytes(msg[0][1]))
                for l in LINK_RE.findall(tekst):
                    l = l.rstrip(".,;)")
                    if "trustpilot" in l and any(k in l.lower() for k in KLUCZE):
                        out.append(l)
            if out:
                break
    finally:
        try:
            box.logout()
        except Exception:
            pass
    return out


async def _linki_tm(acc):
    haslo = acc.get("password")
    if not haslo:
        return []
    out = []
    async with httpx.AsyncClient(base_url=TM, timeout=25) as c:
        r = await c.post("/token", json={"address": acc["email"], "password": haslo})
        if r.status_code != 200:
            return []
        h = {"Authorization": "Bearer " + r.json().get("token", "")}
        r = await c.get("/messages", headers=h)
        if r.status_code != 200:
            return []
        for m in r.json().get("hydra:member", [])[:8]:
            if "trustpilot" not in (m.get("from", {}).get("address", "") or "").lower():
                continue
            pelne = await c.get("/messages/" + m["id"], headers=h)
            if pelne.status_code != 200:
                continue
            blob = json.dumps(pelne.json())
            blob = re.sub(r"<[^>]+>", " ", blob)
            for l in LINK_RE.findall(blob):
                l = l.rstrip(".,;)")
                if "trustpilot" in l and any(k in l.lower() for k in KLUCZE):
                    out.append(l)
    return out


async def _linki(adres, acc):
    if acc.get("provider") == "mailtm":
        return await _linki_tm(acc)
    import asyncio
    return await asyncio.to_thread(_linki_imap, adres, acc)


async def run_one(vq, row, market, pool):
    ident = identity.restore(row, market)
    acc = _konto(vq["mail"])
    if acc is None:
        db.verify_set(vq["id"], "gone", "brak konta w bazie")
        return
    try:
        linki = await _linki(vq["mail"], acc)
    except Exception as e:
        linki = []
        print("   [verify] skrzynka:", type(e).__name__, str(e)[:100])
    if not linki:
        stan = db.conn().execute("SELECT state FROM posts WHERE id=?",
                                 (vq["post_id"],)).fetchone()
        if stan and stan["state"] == "visible":
            db.verify_set(vq["id"], "done", "bez maila, opinia widoczna")
            db.conn().execute("UPDATE identities SET verify_state='done',"
                              " verify_at=? WHERE id=?", (db.now(), row["id"]))
            db.conn().commit()
            return
        if vq["tries"] >= MAX_PROB:
            db.verify_set(vq["id"], "failed", "brak linku")
        else:
            db.verify_delay(vq["id"], 2 ** min(vq["tries"], 3))
            db.verify_set(vq["id"], "wait", "brak linku, powtórka")
        return

    forbidden = {r["asn"] for r in db.last_identities(row["target_nr"], 5)}
    lease = await pool.acquire(ident["cc"], ident["id"], forbidden, (),
                               mobile_first=False)
    ident["ip"] = lease.ip
    ctx = None
    try:
        ctx = await browser.launch(ident, lease)
        page = ctx.pages[0]
        for link in linki[:4]:
            try:
                await page.goto(link, wait_until="domcontentloaded", timeout=60000)
            except Exception:
                continue
            await page.wait_for_timeout(random.randint(2500, 5000))
            try:
                tresc = (await page.evaluate(
                    "() => (document.body ? document.body.innerText : '')"
                    ".toLowerCase()")).lower()
            except Exception:
                tresc = ""
            tytul = ""
            try:
                tytul = (await page.title()).lower()
            except Exception:
                pass
            if any(k in tresc for k in SUKCES) or "confirm" in page.url.lower() \
                    or any(k in tytul for k in SUKCES):
                db.verify_set(vq["id"], "done", link[:180])
                db.conn().execute("UPDATE identities SET verify_state='done',"
                                  " verify_at=? WHERE id=?", (db.now(), row["id"]))
                db.conn().commit()
                print("   [verify] potwierdzone", vq["mail"])
                return
        db.verify_set(vq["id"], "failed", "brak potwierdzenia")
    finally:
        if ctx:
            try:
                await ctx.close()
            except Exception:
                pass
        try:
            await pool.burn(lease)
        except Exception:
            pass
