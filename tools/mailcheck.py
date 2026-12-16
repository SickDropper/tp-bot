"""Diagnostyka i naprawa puli Gmaili dla tp-bot.

Bez flag: raport (maskowany) + test IMAP.
--fix: normalizuje klucze do user/app_pass, przenosi konta z bledem AUTH
       do data/gmail_accounts.dead.json, zostawia tylko sprawne.
"""
from __future__ import annotations

import argparse
import imaplib
import json
import re
import ssl
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
ACC = ROOT / "data" / "gmail_accounts.json"
DEAD = ROOT / "data" / "gmail_accounts.dead.json"
BAK = ROOT / "data" / "gmail_accounts.bak.json"
HOST = "imap.gmail.com"

USER_KEYS = ("user", "username", "email", "login", "mail", "adres")
PASS_KEYS = ("imap_password", "imap_pass", "imap", "app_pass",
             "app_password", "apppass", "password", "pass", "haslo")


def load_env() -> dict:
    out = {}
    if not ENV.exists():
        return out
    for raw in ENV.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def read_entries():
    txt = ACC.read_text(encoding="utf-8-sig", errors="replace").strip()
    if txt[:1] in "[{":
        txt = re.sub(r",(\s*[}\]])", r"\1", txt)
        data = json.loads(txt)
        if isinstance(data, dict):
            for v in data.values():
                if isinstance(v, list):
                    data = v
                    break
        if not isinstance(data, list):
            return []
        raw = data
    else:
        raw = [l for l in txt.splitlines()
               if l.strip() and not l.lstrip().startswith("#")]
    out = []
    for it in raw:
        if isinstance(it, dict):
            u = pick(it, USER_KEYS)[1]
            p = pick(it, PASS_KEYS)[1]
        elif isinstance(it, str) and ":" in it:
            u, p = it.split(":", 1)
        else:
            continue
        u = u.strip()
        if not u:
            continue
        if "@" not in u:
            u += "@gmail.com"
        out.append({"email": u, "imap_password": p.strip().replace(" ", "")})
    return out


def pick(d, keys):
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


def mask_user(u: str) -> str:
    if not u:
        return "<BRAK>"
    if "@" in u:
        loc, dom = u.split("@", 1)
        return (loc[:2] + "***@" + dom) if len(loc) > 2 else "***@" + dom
    return u[:2] + "***"


def mask_pass(p: str) -> str:
    if not p:
        return "<BRAK>"
    core = p.replace(" ", "")
    return f"len={len(p)} spacje={p.count(' ')} {core[:2]}***{core[-2:]}"


def imap_test(user: str, pw: str):
    try:
        m = imaplib.IMAP4_SSL(HOST, 993, ssl_context=ssl.create_default_context())
    except Exception as e:
        return "CONN", f"{type(e).__name__}: {e}"
    try:
        m.login(user, pw.replace(" ", ""))
        m.logout()
        return "OK", ""
    except imaplib.IMAP4.error as e:
        try:
            m.logout()
        except Exception:
            pass
        return "AUTH", str(e)
    except Exception as e:
        return "ERR", f"{type(e).__name__}: {e}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fix", action="store_true")
    ap.add_argument("--no-imap", action="store_true")
    args = ap.parse_args()

    env = load_env()
    print(f"[env] MAIL_PROVIDER = {env.get('MAIL_PROVIDER', '<brak>')}")
    print(f"[env] GMAIL_APP_PASS = {'ustawione' if env.get('GMAIL_APP_PASS') else 'puste'}")
    print(f"[plik] {ACC}  istnieje={ACC.exists()}")

    if not ACC.exists():
        print('\nBRAK PLIKU. Format: [{"user": "konto@gmail.com", "app_pass": "..."}]')
        return

    try:
        entries = read_entries()
    except Exception as e:
        print(f"\n[json] NIE PARSUJE: {type(e).__name__}: {e}")
        return

    print(f"[json] wpisow = {len(entries)}")
    if not entries:
        return
    print(f"[json] klucze 1. wpisu = {sorted(entries[0].keys())}")

    alive, dead, unknown = [], [], []
    ok = auth = other = 0

    for i, e in enumerate(entries, 1):
        ku, user = pick(e, USER_KEYS)
        kp, pw = pick(e, PASS_KEYS)
        print(f"\n--- konto {i} ---")
        print(f"  klucz user = {ku!r} -> {mask_user(user)}")
        print(f"  klucz pass = {kp!r} -> {mask_pass(pw)}")

        if "@" not in user:
            user += "@gmail.com"
        rec = {k: v for k, v in e.items() if k not in USER_KEYS + PASS_KEYS}
        rec["email"] = user
        rec["imap_password"] = pw.replace(" ", "")

        if not user or not pw:
            print("  [BLAD] brak user/app_pass")
            dead.append(rec)
            auth += 1
            continue

        if args.no_imap:
            alive.append(rec)
            continue

        status, err = imap_test(user, pw)
        print(f"  [imap] {status} {err}")
        if status == "OK":
            ok += 1
            alive.append(rec)
        elif status == "AUTH":
            auth += 1
            dead.append(rec)
        else:
            other += 1
            unknown.append(rec)

    print("\n=== PODSUMOWANIE ===")
    print(f"ok={ok}  auth={auth}  inne={other}  razem={len(entries)}")

    if not args.fix:
        if auth or other:
            print("\nUruchom z --fix, zeby znormalizowac klucze i odsiac martwe konta.")
        return

    BAK.write_text(ACC.read_text(encoding="utf-8-sig", errors="replace"), encoding="utf-8")
    print(f"[fix] kopia zapasowa -> {BAK}")

    keep = alive + unknown
    ACC.write_text(json.dumps(keep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[fix] w puli zostaje {len(keep)} kont -> {ACC}")

    if dead:
        old = []
        if DEAD.exists():
            try:
                old = json.loads(DEAD.read_text(encoding="utf-8-sig", errors="replace"))
            except Exception:
                old = []
        for d in dead:
            d["dead_at"] = datetime.now(timezone.utc).isoformat()
        DEAD.write_text(json.dumps(old + dead, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")
        print(f"[fix] odsiane {len(dead)} martwych -> {DEAD}")

    if unknown:
        print(f"[uwaga] {len(unknown)} kont z bledem innym niz AUTH zostalo w puli")


if __name__ == "__main__":
    main()
