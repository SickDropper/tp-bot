# -*- coding: utf-8 -*-
"""Weryfikacja logowania IMAP na kupionych skrzynkach.

Uzycie:
    python -m tools.outlookvet --file dostawa.txt
    python -m tools.outlookvet --file dostawa.txt --proxy "http://user-country-pl-session-{sid}:pw@brd.superproxy.io:22222"
    python -m tools.outlookvet --one adres@outlook.com haslo

Plik wejsciowy: jedna linia = email:haslo (dodatkowe pola po dwukropku sa ignorowane).
Wynik: sprawne -> data/mail_accounts.json, martwe -> dead.txt
"""
import argparse
import asyncio
import base64
import imaplib
import json
import random
import secrets
import socket
import ssl
import string
from pathlib import Path

DEFAULT_HOST = "outlook.office365.com"
OUT = Path("data/mail_accounts.json")
DEAD = Path("dead.txt")


def _tunnel(proxy_url, host, port, timeout):
    from httpx import URL
    u = URL(proxy_url)
    sock = socket.create_connection((u.host, u.port or 8080), timeout)
    auth = ""
    if u.username:
        raw = (u.username + ":" + (u.password or "")).encode()
        auth = "Proxy-Authorization: Basic " + base64.b64encode(raw).decode() + "\r\n"
    sock.sendall(("CONNECT " + host + ":" + str(port) + " HTTP/1.1\r\n"
                  "Host: " + host + ":" + str(port) + "\r\n" + auth + "\r\n").encode())
    resp = b""
    while b"\r\n\r\n" not in resp:
        chunk = sock.recv(4096)
        if not chunk:
            raise OSError("proxy zamknal tunel")
        resp += chunk
    status = resp.split(b"\r\n")[0].decode("latin-1", "ignore")
    if " 200 " not in status:
        raise OSError("proxy odrzucil: " + status)
    return sock


class ProxyIMAP(imaplib.IMAP4_SSL):
    def __init__(self, host, port, proxy, timeout=20):
        self._proxy = proxy
        super().__init__(host, port, timeout=timeout)

    def _create_socket(self, timeout=None):
        sock = _tunnel(self._proxy, self.host, self.port, timeout or self.timeout)
        return self.ssl_context.wrap_socket(sock, server_hostname=self.host)


def _proxy_for(base):
    if not base:
        return None
    if "{sid}" not in base:
        return base
    sid = "".join(secrets.choice(string.ascii_lowercase + string.digits) for _ in range(8))
    return base.replace("{sid}", sid)


def _hint(err):
    t = str(err)
    if "AUTHENTICATE" in t.upper() or "LOGIN failed" in t:
        return "auth - wymaga hasla aplikacji albo IP zablokowane"
    if "timed out" in t.lower():
        return "timeout"
    if "certificate" in t.lower():
        return "certyfikat"
    return t[:100]


def check(email, haslo, host, proxy):
    try:
        if proxy:
            box = ProxyIMAP(host, 993, proxy)
        else:
            box = imaplib.IMAP4_SSL(host, 993, timeout=20)
        box.login(email, haslo)
        typ, _ = box.select("INBOX")
        box.logout()
        return typ == "OK", "OK"
    except Exception as e:
        return False, _hint(e)


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file")
    ap.add_argument("--one", nargs=2, metavar=("EMAIL", "HASLO"))
    ap.add_argument("--host", default=DEFAULT_HOST)
    ap.add_argument("--proxy", default="")
    ap.add_argument("--delay", type=float, default=5.0)
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()

    if a.one:
        ok, msg = await asyncio.to_thread(check, a.one[0], a.one[1], a.host, _proxy_for(a.proxy))
        print(("OK  " if ok else "PAD ") + a.one[0] + " - " + msg)
        return
    if not a.file:
        raise SystemExit("podaj --file albo --one")

    konta = []
    for linia in Path(a.file).read_text("utf-8").splitlines():
        czesci = [c.strip() for c in linia.split(":")]
        if len(czesci) < 2 or not czesci[0]:
            continue
        email = czesci[0] if "@" in czesci[0] else czesci[0] + "@" + a.host.split(".")[-2] + "." + a.host.split(".")[-1]
        konta.append((email, czesci[1]))

    widziane, unikalne = set(), []
    for e, h in konta:
        if e.lower() in widziane:
            continue
        widziane.add(e.lower())
        unikalne.append((e, h))
    print("do sprawdzenia:", len(unikalne), "| host:", a.host)

    dobre, zle = [], []
    for i, (email, haslo) in enumerate(unikalne, 1):
        proxy = _proxy_for(a.proxy)
        ok, msg = await asyncio.to_thread(check, email, haslo, a.host, proxy)
        print(f"[{i}/{len(unikalne)}] " + ("OK  " if ok else "PAD ") + email + " - " + msg)
        if ok:
            dobre.append({"email": email, "pass": haslo, "host": a.host,
                     "oauth": True})
        else:
            zle.append(email + " - " + msg)
        if i < len(unikalne):
            await asyncio.sleep(a.delay + random.uniform(0, 2))

    print(f"\nsprawne: {len(dobre)}  martwe: {len(zle)}")
    if a.dry:
        print("tryb --dry, nic nie zapisano")
        return
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(dobre, ensure_ascii=False, indent=2), "utf-8")
    DEAD.write_text("\n".join(zle), "utf-8")
    print("zapisane:", OUT, "| martwe:", DEAD)


if __name__ == "__main__":
    asyncio.run(main())
