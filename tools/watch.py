import asyncio
import imaplib
import json
import os
from datetime import datetime, timezone

import httpx

import config, db, outbox

TM_API = "https://api.mail.tm"
TP_FROM = "trustpilot"


def _live():
    out = []
    try:
        with open(config.LIVE_MAILBOXES, encoding="utf-8") as f:
            out = json.load(f)
    except Exception:
        out = []
    znane = {r.get("address") for r in out}
    for r in db.mail_keepalive(50):
        if r["email"] in znane:
            continue
        out.append({"address": r["email"], "password": r["password"],
                    "provider": "mailtm" if r["provider"] != "gmail" else "gmail",
                    "until": r["until"]})
    return out


def _save(rows):
    os.makedirs(os.path.dirname(config.LIVE_MAILBOXES) or ".", exist_ok=True)
    with open(config.LIVE_MAILBOXES, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)


def _oid_for(addr):
    row = db.conn().execute(
        "SELECT id FROM outbox WHERE payload LIKE ? ORDER BY id DESC LIMIT 1",
        ('%"email": "' + addr + '"%',)).fetchone()
    return row["id"] if row else None


async def tm(c, rec):
    r = await c.post(TM_API + "/token",
                     json={"address": rec["address"], "password": rec["password"]})
    if r.status_code != 200:
        return
    tok = r.json().get("token")
    h = {"Authorization": "Bearer " + tok}
    msgs = await c.get(TM_API + "/messages", headers=h)
    for m in msgs.json().get("hydra:member", []):
        if TP_FROM not in (m.get("from", {}).get("address", "") or "").lower():
            continue
        full = (await c.get(TM_API + "/messages/" + m["id"], headers=h)).json()
        blob = json.dumps(full).lower()
        if any(k in blob for k in ("verify", "weryfik", "document", "proof", "dowod")):
            oid = _oid_for(rec["address"])
            if oid:
                outbox.finish(oid, "verify_request", "trustpilot prosi o dowod")
            rec["flagged"] = True


def gmail(rec):
    try:
        m = imaplib.IMAP4_SSL("imap.gmail.com")
        m.login(rec["imap_user"], rec["imap_pass"])
        m.select("INBOX")
        typ, data = m.search(None, '(UNSEEN FROM "trustpilot")')
        if data and data[0]:
            oid = _oid_for(rec["address"])
            if oid:
                outbox.finish(oid, "verify_request", "trustpilot prosi o dowod")
                rec["flagged"] = True
        m.logout()
    except Exception:
        pass


async def main():
    db.gb_add(0)
    async with httpx.AsyncClient(timeout=30) as c:
        while True:
            rows = _live()
            now = datetime.now(timezone.utc).isoformat()
            keep = []
            for rec in rows:
                if rec.get("until", "") < now:
                    continue
                keep.append(rec)
                if rec.get("flagged"):
                    continue
                try:
                    if rec["provider"] == "mailtm":
                        await tm(c, rec)
                    elif rec["provider"] == "gmail":
                        await asyncio.to_thread(gmail, rec)
                except Exception as e:
                    print("watch blad", rec["address"], e)
            _save(keep)
            await asyncio.sleep(600)


if __name__ == "__main__":
    asyncio.run(main())
