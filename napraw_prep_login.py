# -*- coding: utf-8 -*-
"""Prep: logowanie zamiast submit na ekranie logowania + zegar Windows.

python napraw_prep_login.py --dry
python napraw_prep_login.py
"""
import py_compile
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DRY = "--dry" in sys.argv
zmiany, bledy = 0, 0


def podmien(wzg, old, new, tag):
    global zmiany, bledy
    p = ROOT / wzg
    if not p.exists():
        print("  BRAK PLIKU:", wzg)
        bledy += 1
        return
    s = p.read_text(encoding="utf-8")
    if new in s:
        print("  pomijam (juz poprawione):", tag)
        return
    if old not in s:
        print("  NIE ZNALEZIONO:", tag)
        bledy += 1
        return
    if DRY:
        print("  [dry] podmienilbym:", tag)
        zmiany += 1
        return
    b = p.with_name(p.name + ".przed-loginprep.bak")
    if not b.exists():
        shutil.copy2(p, b)
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    print("  poprawiono:", tag)
    zmiany += 1


def main():
    print("1) browser.py - rozdzielczosc zegara")
    podmien("browser.py", '''if _sys.platform == "win32":
    import asyncio as _aio''', '''if _sys.platform == "win32":
    import asyncio as _aio
    import ctypes as _ct

    try:
        _ct.windll.winmm.timeBeginPeriod(1)
    except Exception:
        pass''', "timeBeginPeriod")

    print("2) prep.py - logowanie przed wypelnieniem")
    podmien("prep.py", '''        await browser.open_evaluate(page, cel)
        await browser.assert_target(page, cel)
        await browser.fill_review(page, body["stars"], body, body["days_back"],
                                  False)''', '''        await browser.open_evaluate(page, cel)
        await browser.dismiss_consent(page)
        wylogowane = ("users/connect" in page.url
                      or await page.locator("#email-lookup").count()
                      or await page.locator(
                          'button:has-text("Continue with email")').count())
        if wylogowane:
            print("   [prep] wylogowane, loguje ponownie")
            page = await zaloguj(page, ident, cel)
        await browser.assert_target(page, cel)
        await browser.fill_review(page, body["stars"], body, body["days_back"],
                                  False)''', "logowanie w prep")

    print("\nzmian:", zmiany, "| bledow:", bledy)
    if DRY:
        print("tryb --dry, nic nie zapisano")
        return
    if bledy:
        print("UWAGA: czesc blokow nie znaleziona.")
    for plik in ("browser.py", "prep.py"):
        py_compile.compile(ROOT / plik, doraise=True)
        print(plik + ": skladnia OK")


if __name__ == "__main__":
    main()
