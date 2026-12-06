# -*- coding: utf-8 -*-
"""Potwierdzanie opinii linkiem z maila Trustpilot, w profilu konta."""
import email
import imaplib
import random
import re

import browser, config, db, identity, mailbox as mb
import tools.xoauth as xoauth

LINK_RE = re.compile(r"https?://[^\s\"'<>]{20,200}")
KLUCZE = ("confirm", "verify", "verification", "potwierdz", "bestatig", "bestaetig")
SUKCES = ("confirmed", "potwierdzon", "dziękujemy", "thank", "verified",
          "bestätigt", "bestatigt")


def _konto(adres):
    try:
        for a in mb._read_json(mb._pool_path()):
            if str(a.get("email", "")).lower() == adres.lower():
                return a
    except Exception:
        pass
    return None


def _login(adres, acc):
    tok = xoauth.token(adres)
    host = mb._host_for(acc or {})
    box = imaplib.IMAP4_SSL(host, 993, timeout=25)
    box.authenticate("XOAUTH2", lambda _: (
        "user=" + adres + "\x01auth=Bearer " + tok + "\x01\x01").encode())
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


def _linki(adres, acc):
    box = _login(adres, acc)
    out = []
    try:
        for folder in ("INBOX", '"Junk Email"', '"Junk"'):
            try:
                typ, _ = box.select(folder)
            except Exception:
                continue
            if typ != "OK":
                continue
            typ, dane = box.search(None, '(FROM "trustpilot")')
            if typ != "OK":
                continue
            for i in reversed(dane[0].split()[-6:]):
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


async def run_one(vq, row, market, pool):
    ident = identity.restore(row, market)
    acc = _konto(vq["mail"])
    if acc is None:
        db.verify_set(vq["id"], "gone", "brak konta w puli")
        return
    linki = _linki(vq["mail"], acc)
    if not linki:
        if vq["tries"] >= 3:
            db.verify_set(vq["id"], "failed", "brak linku")
        else:
            db.verify_set(vq["id"], "wait", "brak linku, powtórka")
        return

    forbidden = {r["asn"] for r in db.last_identities(row["target_nr"], 5)}
    lease = await pool.acquire(ident["cc"], ident["id"], forbidden, ())
    ident["ip"] = lease.ip
    ctx = None
    try:
        ctx = await browser.launch(ident, lease)
        page = ctx.pages[0]
        for link in linki[:3]:
            try:
                await page.goto(link, wait_until="domcontentloaded", timeout=60000)
            except Exception:
                continue
            await page.wait_for_timeout(random.randint(2500, 5000))
            try:
                tresc = (await page.evaluate(
                    "() => document.body ? document.body.innerText.toLowerCase() : ''"))
            except Exception:
                tresc = ""
            if any(k in tresc for k in SUKCES):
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
