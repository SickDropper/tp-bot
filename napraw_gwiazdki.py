# -*- coding: utf-8 -*-
"""Logowanie w prepie + odporne klikniecie gwiazdek.

python napraw_gwiazdki.py --dry
python napraw_gwiazdki.py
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
    b = p.with_name(p.name + ".przed-gwiazdki.bak")
    if not b.exists():
        shutil.copy2(p, b)
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    print("  poprawiono:", tag)
    zmiany += 1


def main():
    print("1) prep.py - logowanie przed wypelnieniem")
    podmien("prep.py", '''        await browser.open_evaluate(page, cel)
        await browser.assert_target(page, cel)''', '''        await browser.open_evaluate(page, cel)
        await browser.dismiss_consent(page)
        wylogowane = ("users/connect" in page.url
                      or await page.locator("#email-lookup").count()
                      or await page.locator(
                          'button:has-text("Continue with email")').count())
        if wylogowane:
            print("   [prep] wylogowane, loguje ponownie")
            page = await zaloguj(page, ident, cel)
        await browser.assert_target(page, cel)''', "logowanie w prep")

    print("2) browser.py - gwiazdki przez check")
    podmien("browser.py", '''    el = page.locator('[class*="star-rating"] button, [data-star-rating] button')
    if await el.count() >= stars:
        await el.nth(stars - 1).click()
    else:
        await page.locator('[aria-label*="' + str(stars) + '"]:visible').first.click()''',
            '''    el = page.locator('[class*="star-rating"] button, [data-star-rating] button')
    if await el.count() >= stars:
        gwiazda = el.nth(stars - 1)
    else:
        gwiazda = page.locator('[aria-label*="' + str(stars) + '"]:visible').first
    try:
        await gwiazda.click(timeout=6000)
    except Exception:
        try:
            await gwiazda.check(force=True, timeout=4000)
        except Exception:
            await gwiazda.evaluate("e => e.click()")''', "gwiazdki check")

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
