# -*- coding: utf-8 -*-
"""Kod logowania: tylko mail 'Log in', kod wprost z tematu.

python napraw_kod.py --dry
python napraw_kod.py
"""
import py_compile
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DRY = "--dry" in sys.argv
BAK = ".przed-kodem.bak"
zmiany, bledy = 0, 0


def podmien(old, new, tag):
    global zmiany, bledy
    p = ROOT / "mailbox.py"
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
    print("1) wzorzec czterech cyfr")
    podmien('SIX_RE = re.compile(r"(?<!\\d)(\\d{6})(?!\\d)")',
            'FOUR_RE = re.compile(r"(?:code|kod|verification|bestätig|kód)'
            '[^0-9]{0,40}(\\d{4})(?!\\d)", re.I)\n'
            'SIX_RE = re.compile(r"(?<!\\d)(\\d{6})(?!\\d)")', "wzorzec FOUR_RE")

    print("2) _extract woli cztery cyfry")
    podmien('''    """Kod z maila: skleja cyfry rozbite spacja, woli szesc cyfr, pomija lata."""
    t = re.sub(r"(?<=\\d)[\\s\\u00a0](?=\\d)", "", text or "")
    m = CODE_RE.search(t)''', '''    """Kod z maila: skleja cyfry rozbite spacja, woli cztery cyfry przy 'code'."""
    t = re.sub(r"(?<=\\d)[\\s\\u00a0](?=\\d)", "", text or "")
    m = FOUR_RE.search(t)
    if m:
        return m.group(1)
    m = CODE_RE.search(t)''', "_extract")

    print("3) filtr po temacie maila")
    podmien('''                ids = self._ids(box, '(UNSEEN FROM "trustpilot")')
                if not ids:
                    ids = self._ids(box, "UNSEEN")''',
            '''                ids = self._ids(box, '(UNSEEN FROM "trustpilot"'
                                ' SUBJECT "Log in")')
                if not ids:
                    ids = self._ids(box, '(UNSEEN FROM "trustpilot")')
                if not ids:
                    ids = self._ids(box, "UNSEEN")''', "filtr tematu")

    print("4) kod wprost z tematu")
    podmien('''                    kod = _extract("\\n".join(czesci) + " "
                                   + (parsed.get("Subject") or ""))''',
            '''                    temat = parsed.get("Subject") or ""
                    kod = ""
                    mt = re.search(r"(?:code|kod)\\D{0,10}(\\d{4})(?!\\d)",
                                   temat, re.I)
                    if mt:
                        kod = mt.group(1)
                    if not kod:
                        kod = _extract("\\n".join(czesci) + " " + temat)''',
            "kod z tematu")

    print("\nzmian:", zmiany, "| bledow:", bledy)
    if DRY:
        print("tryb --dry, nic nie zapisano")
        return
    if bledy:
        print("UWAGA: czesc blokow nie znaleziona.")
    py_compile.compile(ROOT / "mailbox.py", doraise=True)
    print("mailbox.py: skladnia OK")


if __name__ == "__main__":
    main()
