# -*- coding: utf-8 -*-
"""Poprawny URL evaluate i klik 'Continue with email'.

python napraw_evaluate.py --dry
python napraw_evaluate.py
"""
import py_compile
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DRY = "--dry" in sys.argv
BAK = ".przed-evaluate.bak"
zmiany, bledy = 0, 0


def podmien(old, new, tag):
    global zmiany, bledy
    p = ROOT / "browser.py"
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
    b = p.with_name(p.name + BAK)
    if not b.exists():
        shutil.copy2(p, b)
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    print("  poprawiono:", tag)
    zmiany += 1


def main():
    print("1) open_evaluate bez podwojonego schematu")
    podmien('''async def open_evaluate(page, target):
    for attempt in range(3):
        try:
            await _goto(page, target["evaluate"], wait_until="domcontentloaded",
                        timeout=60000)''', '''async def open_evaluate(page, target):
    url = "https://www.trustpilot.com/evaluate/" + bare(target["domain"])
    for attempt in range(3):
        try:
            await _goto(page, url, wait_until="domcontentloaded",
                        timeout=60000)''', "url evaluate")

    print("2) klik 'Continue with email'")
    podmien('''        if not zrobione:
            for wzor, opis in (("continue with email", "form"),''',
            '''        if not zrobione:
            for sel in ('button:has-text("Continue with email")',
                        'a:has-text("Continue with email")',
                        '[role="button"]:has-text("Continue with email")'):
                if await _widoczny(page, sel):
                    try:
                        await page.locator(sel).last.click(force=True,
                                                           timeout=4000)
                        print("   [form] continue with email (klik)")
                        zrobione = True
                        break
                    except Exception:
                        pass

        if not zrobione:
            for wzor, opis in (("continue with email", "form"),''', "klik continue")

    print("\nzmian:", zmiany, "| bledow:", bledy)
    if DRY:
        print("tryb --dry, nic nie zapisano")
        return
    if bledy:
        print("UWAGA: czesc blokow nie znaleziona.")
    py_compile.compile(ROOT / "browser.py", doraise=True)
    print("browser.py: skladnia OK")


if __name__ == "__main__":
    main()
