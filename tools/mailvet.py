# -*- coding: utf-8 -*-
"""Weryfikacja puli maili przez IMAP (XOAUTH2). Martwe konta oznacza failed_at."""
import argparse
import asyncio
import base64
import http.client
import imaplib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlsplit

import tools.xoauth as xoauth

POOL = Path("data/mail_accounts.json")
DEAD = Path("data/mail_dead.txt")

HOSTS = {"outlook.com": "imap.outlook.com", "hotmail.com": "imap.outlook.com",
         "live.com": "imap.outlook.com", "msn.com": "imap.outlook.com",
         "gmail.com": "imap.gmail.com", "googlemail.com": "imap.gmail.com",
         "yandex.com": "imap.yandex.com", "yandex.ru": "imap.yandex.com"}


class ProxyIMAP(imaplib.IMAP4_SSL):
    def __init__(self, host, port, proxy_url):
        self._proxy = proxy_url
        imaplib.IMAP4_SSL.__init__(self, host, port)

    def open(self, host="", port=993, timeout=30):
        self.host, self.port = host, port
        p = urlsplit(self._proxy)
        conn = http.client.HTTPSConnection(p.hostname, p.port or 8080, timeout=timeout)
        naglowki = {}
        if p.username:
            dane = unquote(p.username) + ":" + unquote(p.password or "")
            naglowki["Proxy-Authorization"] = "Basic " + base64.b64encode(
                dane.encode()).decode()
        conn.set_tunnel(host, port, headers=naglowki)
        conn.connect()
        self.sock = conn.sock
        self.file = self.sock.makefile("rb")


def _host_for(a):
    h = (a.get("host") or "").strip()
    if h:
        return h
    dom = str(a.get("email", "")).split("@")[-1].lower()
    return HOSTS.get(dom, "imap." + dom)


def _tokeny():
    try:
        return {k.lower() for k in json.loads(xoauth.STORE.read_text("utf-8"))}
    except Exception:
        return set()


def _token(adres):
    try:
        return asyncio.run(xoauth.token(adres))
    except Exception as e:
        return None


def _hint(e):
    t = str(e)
    up = t.upper()
    if "AUTHENTICATE" in up or "LOGIN FAILED" in up:
        return "auth - token odrzucony"
    if "BASIC AUTHENTICATION IS DISABLED" in up:
        return "basic auth - brak tokenu"
    if "TOO MANY" in up or "LIMIT" in up:
        return "limit logowan"
    if "timed out" in t.lower():
        return "timeout"
    if "certificate" in t.lower():
        return "certyfikat"
    return t[:100]


def sprawdz(a, proxy, tokeny):
    adres = a["email"]
    tok = None
    if adres.lower() in tokeny:
        tok = _token(adres)
        if not tok:
            return False, "token nie odswiezyl sie"
    try:
        host = _host_for(a)
        box = ProxyIMAP(host, 993, proxy) if proxy else imaplib.IMAP4_SSL(
            host, 993, timeout=25)
        if tok:
            box.authenticate("XOAUTH2", lambda _: (
                "user=" + adres + "\x01auth=Bearer " + tok + "\x01\x01").encode())
        else:
            box.login(adres, a["pass"])
        typ, _ = box.select("INBOX")
        try:
            box.logout()
        except Exception:
            pass
        return typ == "OK", "OK"
    except Exception as e:
        return False, _hint(e)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--proxy", default="", help="pelny URL proxy, opcjonalnie")
    ap.add_argument("--delay", type=float, default=4.0)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--one", nargs=2, metavar=("EMAIL", "HASLO"))
    a = ap.parse_args()

    tokeny = _tokeny()

    if a.one:
        ok, msg = sprawdz({"email": a.one[0], "pass": a.one[1]}, a.proxy, tokeny)
        print(("OK  " if ok else "PAD ") + a.one[0] + " - " + msg)
        return

    if not POOL.exists():
        raise SystemExit("brak pliku puli: " + str(POOL))

    konta = json.loads(POOL.read_text(encoding="utf-8-sig"))
    konta = [k for k in konta if isinstance(k, dict) and k.get("email")]

    widziane, unikaty = set(), []
    for k in konta:
        adres = k["email"].lower()
        if adres in widziane:
            continue
        widziane.add(adres)
        unikaty.append(k)

    wolne = [k for k in unikaty if not k.get("used_at")]
    z_tokenem = [k for k in wolne if k["email"].lower() in tokeny]
    bez_tokenu = [k for k in wolne if k["email"].lower() not in tokeny]

    do_sprawdzenia = z_tokenem + bez_tokenu
    if a.limit:
        do_sprawdzenia = do_sprawdzenia[:a.limit]

    print("konta w puli:", len(unikaty), "(duplikaty:", len(konta) - len(unikaty), ")")
    print("wolne:", len(wolne), "| z tokenem:", len(z_tokenem),
          "| bez tokenu:", len(bez_tokenu))
    print("do sprawdzenia:", len(do_sprawdzenia),
          "| proxy:", "tak" if a.proxy else "nie")
    print()

    dobre, zle = [], []
    for i, k in enumerate(do_sprawdzenia, 1):
        ok, msg = sprawdz(k, a.proxy, tokeny)
        print(("%3d " % i) + ("OK   " if ok else "PAD  ") + k["email"] + " - " + msg)
        if ok:
            dobre.append(k["email"])
            k.pop("failed_at", None)
        else:
            zle.append(k["email"] + " - " + msg)
            k["failed_at"] = datetime.now(timezone.utc).isoformat()
        if i < len(do_sprawdzenia):
            time.sleep(a.delay)

    print()
    print("sprawne:", len(dobre), "| martwe:", len(zle))

    if a.dry:
        print("tryb --dry, plik bez zmian")
        return

    if zle:
        DEAD.parent.mkdir(parents=True, exist_ok=True)
        with DEAD.open("a", encoding="utf-8") as f:
            for linia in zle:
                f.write(linia + "\n")

    POOL.write_text(json.dumps(unikaty, ensure_ascii=False, indent=2),
                    encoding="utf-8")
    print("martwe dopisane do", DEAD, "i oznaczone failed_at")
    if zle:
        print("zglos do wymiany w oknie gwarancji:", len(zle), "szt.")


if __name__ == "__main__":
    main()
