# -*- coding: utf-8 -*-
"""Proba sesji przez users/connect + logowanie przed wypelnianiem.

python napraw_probe.py
"""
import py_compile
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
zmiany = 0

PROBE = '''async def stan_konta(page, ident):
    """True = sesja zyje. False = wylogowany (connect nie przekierowal)."""
    try:
        await _goto(page, "https://www.trustpilot.com/users/connect?locale="
                    + ident["locale"], wait_until="domcontentloaded",
                    timeout=60000)
    except Exception:
        return False
    await page.wait_for_timeout(2500)
    return "users/connect" not in page.url


'''


def kopia(p):
    b = p.with_name(p.name + ".przed-probe.bak")
    if not b.exists():
        shutil.copy2(p, b)


def main():
    global zmiany

    print("1) browser.py - funkcja proby")
    p = ROOT / "browser.py"
    s = p.read_text(encoding="utf-8")
    if "async def stan_konta" in s:
        print("  pomijam (juz jest)")
    else:
        kopia(p)
        s = s.replace("async def open_evaluate(page, target):",
                      PROBE + "async def open_evaluate(page, target):", 1)
        p.write_text(s, encoding="utf-8")
        print("  dodano stan_konta")
        zmiany += 1

    print("2) prep.py - proba przed open_evaluate")
    p = ROOT / "prep.py"
    lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
    if any("stan_konta" in l for l in lines):
        print("  pomijam (juz jest)")
    else:
        start = end = None
        for i, l in enumerate(lines):
            if (l.strip() == "await browser.open_evaluate(page, cel)"
                    and l.startswith("        ") and start is None):
                start = i
            if start is not None and l.strip() == (
                    "page = await zaloguj(page, ident, cel)"):
                end = i
                break
        if start is None or end is None:
            print("  NIE ZNALEZIONO zakresu")
        else:
            kopia(p)
            lines[start:end + 1] = [
                '        if not await browser.stan_konta(page, ident):\n',
                '            print("   [prep] wylogowane, loguje ponownie")\n',
                '            page = await zaloguj(page, ident, cel)\n',
                '        await browser.open_evaluate(page, cel)\n',
            ]
            p.write_text("".join(lines), encoding="utf-8")
            print("  podmieniono zakres linii", start + 1, "-", end + 1)
            zmiany += 1

    print("3) orchestrator.py - proba przed open_evaluate")
    p = ROOT / "orchestrator.py"
    lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
    if any("stan_konta" in l for l in lines):
        print("  pomijam (juz jest)")
    else:
        idx = None
        for i, l in enumerate(lines):
            if (l.strip() == "await browser.open_evaluate(page, target)"
                    and l.startswith("        ")):
                idx = i
                break
        if idx is None:
            print("  NIE ZNALEZIONO open_evaluate w _one_warm")
        else:
            kopia(p)
            lines[idx:idx] = [
                '        if not await browser.stan_konta(page, ident):\n',
                '            print("   [warm] wylogowane, loguje ponownie")\n',
                '            page = await prep.zaloguj(page, ident, target)\n',
            ]
            p.write_text("".join(lines), encoding="utf-8")
            print("  wstawiono przed linia", idx + 1)
            zmiany += 1

    print("\nzmian:", zmiany)
    for plik in ("browser.py", "prep.py", "orchestrator.py"):
        py_compile.compile(ROOT / plik, doraise=True)
        print(plik + ": skladnia OK")


if __name__ == "__main__":
    main()
