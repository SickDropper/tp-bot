# -*- coding: utf-8 -*-
import asyncio, json, os
from pathlib import Path

import tools.xoauth as xoauth
from tools.oauthvet import imap

OAUTH = Path("data/oauth.json")
OUT = Path("data/mail_accounts.json")
DEAD = Path("dead.txt")
DOST = Path("dostawa.txt")
HOST = "outlook.office365.com"


def _w(path, data):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")
    os.replace(tmp, path)


def _hasla():
    m = {}
    if DOST.exists():
        for l in DOST.read_text("utf-8").splitlines():
            p = l.strip().split(":")
            if len(p) >= 2:
                m[p[0].lower()] = p[1]
    return m


async def main():
    baza = json.loads(OAUTH.read_text("utf-8")) if OAUTH.exists() else {}
    pula = json.loads(OUT.read_text("utf-8")) if OUT.exists() else []
    w_puli = {a["email"].lower() for a in pula}
    hasla = _hasla()
    cele = [e for e in baza if e not in w_puli]
    print(f"tokenow: {len(baza)} | w puli: {len(w_puli)} | do sprawdzenia: {len(cele)}")
    if not cele:
        return

    lock = asyncio.Lock()
    tok_lock = asyncio.Lock()
    sem = asyncio.Semaphore(10)
    ok, pad, martwe = 0, 0, []

    async def jeden(email):
        nonlocal ok, pad
        try:
            async with tok_lock:
                tok = await xoauth.token(email)
            async with sem:
                await asyncio.to_thread(imap, email, tok)
        except Exception as e:
            pad += 1
            martwe.append(f"{email} - {type(e).__name__}: {str(e)[:90]}")
            return
        async with lock:
            pula.append({"email": email, "pass": hasla.get(email, ""),
                         "host": HOST, "oauth": True})
            ok += 1
            if ok % 20 == 0:
                _w(OUT, pula)
                print(f"ok: {ok} | pad: {pad}")

    try:
        await asyncio.gather(*(jeden(e) for e in cele))
    finally:
        _w(OUT, pula)
        DEAD.write_text("\n".join(martwe) + "\n", "utf-8")
        print(f"\ndodane: {ok} | pad: {pad} | pula: {len(pula)}")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nprzerwane, stan zapisany")
