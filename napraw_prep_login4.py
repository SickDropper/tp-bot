# -*- coding: utf-8 -*-
"""Wstawia logowanie do prep.run_one i pokazuje wstawke.

python napraw_prep_login4.py
"""
import py_compile
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ZNAK = "[prep] wylogowane"

BLOK = [
    '        await browser.dismiss_consent(page)\n',
    '        wylogowane = ("users/connect" in page.url\n',
    '                      or await page.locator("#email-lookup").count()\n',
    '                      or await page.locator(\n',
    "                          'button:has-text(\"Continue with email\")').count())\n",
    '        if wylogowane:\n',
    '            print("   ' + ZNAK + ', loguje ponownie")\n',
    '            page = await zaloguj(page, ident, cel)\n',
]


def main():
    p = ROOT / "prep.py"
    lines = p.read_text(encoding="utf-8").splitlines(keepends=True)

    if any(ZNAK in l for l in lines):
        print("juz poprawione")
        return

    idx = None
    for i, l in enumerate(lines):
        if l.strip() == "await browser.open_evaluate(page, cel)":
            idx = i
            break
    if idx is None:
        raise SystemExit("nie znalazlem linii open_evaluate(page, cel)")

    b = p.with_name(p.name + ".przed-login4.bak")
    if not b.exists():
        shutil.copy2(p, b)
    lines[idx + 1:idx + 1] = BLOK
    p.write_text("".join(lines), encoding="utf-8")

    print("wstawiono po linii", idx + 1)
    for l in lines[max(0, idx - 1):idx + len(BLOK) + 2]:
        print("  |", l.rstrip())
    py_compile.compile(p, doraise=True)
    print("prep.py: skladnia OK")


if __name__ == "__main__":
    main()
