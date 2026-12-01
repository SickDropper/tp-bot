# -*- coding: utf-8 -*-
"""Weryfikacja kont z refresh tokenem: email:haslo:refresh_token:client_id

Uzycie:
    python -m tools.oauthvet dostawa.txt
    python -m tools.oauthvet dostawa.txt 25     # tylko pierwsze 25 nieuzytych

Konta juz obecne w data/oauth.json sa pomijane.
Sprawne dopisywane do puli, martwe do dead.txt.
"""
import asyncio
import imaplib
import json
import sys
import time
from pathlib import Path

import httpx

HOST = "outlook.office365.com"
SCOPE = "https://outlook.office.com/IMAP.AccessAsUser.All offline_access"
TOKEN_URL = "https://login.microsoftonline.com/consumers/oauth2/v2.0/token"
OUT = Path("data/mail_accounts.json")
OAUTH = Path("data/oauth.json")
DEAD = Path("dead.txt")


def parse(linia):
    linia = linia.strip()
    if not linia or linia.count(":") < 3:
        return None
    email, reszta = linia.split(":", 1)
    przed, client = reszta.rsplit(":", 1)
    haslo, refresh = przed.split(":", 1)
    return email.strip(), haslo.strip(), refresh.strip(), client.strip()


async def access(email, refresh, client):
    ostatni = None
    for proba in range(3):
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(60.0), trust_env=False) as c:
                r = await c.post(TOKEN_URL, data={
                    "client_id": client, "grant_type": "refresh_token",
                    "refresh_token": refresh, "scope": SCOPE})
            if r.status_code != 200:
                raise RuntimeError(r.text[:200])
            d = r.json()
            if "access_token" not in d:
                raise RuntimeError(d.get("error", "?") + ": "
                                   + str(d.get("error_description"))[:120])
            return d["access_token"], d
        except (httpx.TimeoutException, httpx.TransportError) as e:
            ostatni = e
            await asyncio.sleep(2 + proba * 3)
    raise RuntimeError("siec: " + type(ostatni).__name__)


def imap(email, tok):
    box = imaplib.IMAP4_SSL(HOST, 993, timeout=20)
    box.authenticate("XOAUTH2", lambda _: (
        "user=" + email + "\x01auth=Bearer " + tok + "\x01\x01").encode())
    box.select("INBOX")
    box.logout()


def zapisz_oauth(email, d, client):
    baza = json.loads(OAUTH.read_text("utf-8")) if OAUTH.exists() else {}
    baza[email.lower()] = {"refresh": d["refresh_token"], "client": client,
                           "access": d["access_token"],
                           "do": time.time() + d.get("expires_in", 3600) - 120}
    OAUTH.parent.mkdir(parents=True, exist_ok=True)
    OAUTH.write_text(json.dumps(baza, ensure_ascii=False, indent=2), "utf-8")


def dopisz_pule(email, haslo):
    pula = json.loads(OUT.read_text("utf-8")) if OUT.exists() else []
    for a in pula:
        if a["email"].lower() == email.lower():
            a["oauth"] = True
            a.pop("failed_at", None)
            OUT.write_text(json.dumps(pula, ensure_ascii=False, indent=2), "utf-8")
            return
    pula.append({"email": email, "pass": haslo, "host": HOST, "oauth": True})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(pula, ensure_ascii=False, indent=2), "utf-8")


async def main():
    if len(sys.argv) < 2:
        raise SystemExit("podaj plik z dostawa")
    plik = Path(sys.argv[1])
    if not plik.exists():
        raise SystemExit("brak pliku " + str(plik))
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 0

    pary = [p for p in (parse(l) for l in plik.read_text("utf-8").splitlines()) if p]
    print("linii w pliku:", len(pary))
    if not pary:
        raise SystemExit("nic nie sparsowano, sprawdz format email:haslo:refresh:client")

    zrobione = ({k.lower() for k in json.loads(OAUTH.read_text("utf-8"))}
                if OAUTH.exists() else set())

    dobre, zle, pom = 0, 0, 0
    podjete = 0
    for email, haslo, refresh, client in pary:
        if email.lower() in zrobione:
            pom += 1
            print("--   ", email, "(juz sprawdzony)")
            continue
        if limit and podjete >= limit:
            break
        podjete += 1
        try:
            tok, d = await access(email, refresh, client)
            zapisz_oauth(email, d, client)
            imap(email, tok)
            dopisz_pule(email, haslo)
            dobre += 1
            print("OK   ", email)
        except Exception as e:
            zle += 1
            with DEAD.open("a", encoding="utf-8") as f:
                f.write(email + " - " + str(e)[:120] + "\n")
            print("PAD  ", email, "-", str(e)[:120])
        await asyncio.sleep(2)

    print("\nsprawne:", dobre, " martwe:", zle, " pominiete:", pom)
    print("pula:", len(json.loads(OUT.read_text("utf-8"))) if OUT.exists() else 0)


if __name__ == "__main__":
    asyncio.run(main())
