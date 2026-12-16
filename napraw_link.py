# -*- coding: utf-8 -*-
"""Link do opinii: pomija URL-e, ktore juz sa w bazie.

python napraw_link.py --dry
python napraw_link.py
"""
import py_compile
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DRY = "--dry" in sys.argv
BAK = ".przed-link.bak"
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
    b = p.with_name(p.name + BAK)
    if not b.exists():
        shutil.copy2(p, b)
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    print("  poprawiono:", tag)
    zmiany += 1


def main():
    if not (ROOT / "browser.py").exists():
        raise SystemExit("uruchom z katalogu glownego repo")

    print("1) browser.py - _review_link z lista znanych")
    podmien("browser.py", '''async def _review_link(page):
    try:
        return await page.evaluate("""() => {
            const a = [...document.querySelectorAll('a[href*="/reviews/"]')];
            return a.length ? a[0].href : "";
        }""")
    except Exception:
        return ""''', '''async def _review_link(page, znane=()):
    """Pierwszy link do opinii, ktorego nie ma jeszcze w bazie."""
    try:
        links = await page.evaluate("""() => {
            return [...document.querySelectorAll('a[href*="/reviews/"]')]
                   .map(a => a.href);
        }""")
    except Exception:
        return ""
    if not links:
        return ""
    znane = set(znane or ())
    for h in links:
        if h not in znane:
            return h
    return links[0]''', "sygnatura _review_link")

    print("2) browser.py - submit przyjmuje znane")
    podmien("browser.py", "async def submit(page):",
            "async def submit(page, znane=()):", "sygnatura submit")

    print("3) browser.py - przekazanie znanych")
    podmien("browser.py", "    href = await _review_link(page)",
            "    href = await _review_link(page, znane)", "pierwszy odczyt linku")
    podmien("browser.py", "        href = await _review_link(page) or href",
            "        href = await _review_link(page, znane) or href",
            "odczyt linku w petli")

    print("4) prep.py - znane linki konta")
    podmien("prep.py", "        url = await browser.submit(page)", '''        znane = {r["url"] for r in db.conn().execute(
            "SELECT url FROM posts WHERE identity_id=? AND url<>''",
            (ident["id"],))}
        url = await browser.submit(page, znane)''', "znane linki konta")

    print("5) orchestrator.py - znane linki targetu")
    podmien("orchestrator.py", """            return None
        url = await browser.submit(page)""", """            return None
        znane = {r["url"] for r in db.conn().execute(
            "SELECT url FROM posts WHERE nr=? AND url<>''", (target["nr"],))}
        url = await browser.submit(page, znane)""", "znane linki warm")
    podmien("orchestrator.py", """            return None

        url = await browser.submit(page)""", """            return None

        znane = {r["url"] for r in db.conn().execute(
            "SELECT url FROM posts WHERE nr=? AND url<>''", (target["nr"],))}
        url = await browser.submit(page, znane)""", "znane linki signup")

    print("\nzmian:", zmiany, "| bledow:", bledy)
    if DRY:
        print("tryb --dry, nic nie zapisano")
        return
    if bledy:
        print("UWAGA: czesc blokow nie znaleziona - sprawdz recznie.")
    sprawdz()


def sprawdz():
    print("\n--- kontrola ---")
    for plik in ("browser.py", "prep.py", "orchestrator.py"):
        try:
            py_compile.compile(ROOT / plik, doraise=True)
            print(plik + ": skladnia OK")
        except Exception as e:
            print(plik + ": BLAD", e)
    s = (ROOT / "browser.py").read_text(encoding="utf-8")
    print("submit z parametrem:", "async def submit(page, znane=())" in s)
    print("\nDalej: python -m tools.preptest")


if __name__ == "__main__":
    main()
