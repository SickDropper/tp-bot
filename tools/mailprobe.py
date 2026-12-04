"""Izolowany test sciezki mailowej: konto z puli -> IMAP -> oczekiwanie na kod."""
from __future__ import annotations

import argparse
import asyncio
import imaplib
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import mailbox as mb  # noqa: E402


def raw_check(user: str, pw: str) -> None:
    print("[imap] proba logowania, timeout 20 s")
    try:
        m = imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=20)
    except Exception as e:
        print("  [imap] CONN", type(e).__name__, e)
        return
    try:
        m.login(user, pw.replace(" ", ""))
        print("  [imap] LOGIN OK")
    except imaplib.IMAP4.error as e:
        print("  [imap] AUTH", e)
        try:
            m.logout()
        except Exception:
            pass
        return
    try:
        typ, data = m.select("INBOX")
        print("  [select]", typ, data)
        typ, data = m.search(None, "ALL")
        n_all = len(data[0].split()) if data and data[0] else 0
        typ, data = m.search(None, '(UNSEEN FROM "trustpilot")')
        n_tp = len(data[0].split()) if data and data[0] else 0
        print(f"  [licznik] wszystkich={n_all} unseen_od_trustpilot={n_tp}")
    finally:
        try:
            m.logout()
        except Exception:
            pass


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wait", type=int, default=20)
    args = ap.parse_args()

    box = mb.Mailbox()
    box.provider = "pool"
    print("[create] wybieram konto z puli...")
    try:
        await box.create()
    except Exception as e:
        print("[create] BLAD", type(e).__name__, e)
        return

    print("[adres]", box.address)
    print("[host]", box._host, "oauth=", box._oauth)
    print("[imap_user]", box._cred[0] if box._cred else None)
    print("[imap_pass]", "PUSTE" if not (box._cred and box._cred[1])
          else f"ustawione, len={len(box._cred[1])}")

    if not box._cred or not box._cred[1]:
        print("[!] brak hasla - to jest przyczyna 'Empty username or password'")
        return

    await asyncio.to_thread(raw_check, *box._cred)

    print(f"[czekam] {args.wait} s na maila od trustpilot")
    task = asyncio.create_task(box.wait_code())
    try:
        code = await asyncio.wait_for(asyncio.shield(task), timeout=args.wait)
        print("[KOD]", code)
    except asyncio.TimeoutError:
        print("[brak kodu] w", args.wait, "s")
    except Exception as e:
        print("[blad]", type(e).__name__, e)


if __name__ == "__main__":
    asyncio.run(main())
