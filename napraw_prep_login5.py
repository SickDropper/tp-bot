# -*- coding: utf-8 -*-
"""Przywraca prep.py z kopii i wstawia logowanie w run_one (wciecie 8).

python napraw_prep_login5.py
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
    bak = p.with_name(p.name + ".przed-login4.bak")
    if bak.exists():
        shutil.copy2(bak, p)
        print("przywrocono z", bak.name)

    lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
    idx = None
    for i, l in enumerate(lines):
        if (l.strip() == "await browser.open_evaluate(page, cel)"
                and l.startswith("        ")):
            idx = i
            break
    if idx is None:
        raise SystemExit("brak open_evaluate na wcieciu 8 - sprawdz recznie")

    lines[idx + 1:idx + 1] = BLOK
    p.write_text("".join(lines), encoding="utf-8")

    print("wstawiono po linii", idx + 1)
    for l in lines[max(0, idx - 2):idx + len(BLOK) + 3]:
        print("  |", l.rstrip())
    py_compile.compile(p, doraise=True)
    print("prep.py: skladnia OK")


if __name__ == "__main__":
    main()
