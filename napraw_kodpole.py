# -*- coding: utf-8 -*-
"""Pole kodu rozpoznawane po placeholderze, sprawdzane przed polem imienia.

python napraw_kodpole.py
"""
import py_compile
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
p = ROOT / "browser.py"
s = p.read_text(encoding="utf-8")
zmiany = 0


def podmien(old, new, tag):
    global s, zmiany
    if new in s:
        print("  pomijam (juz poprawione):", tag)
        return
    if old not in s:
        raise SystemExit("NIE ZNALEZIONO: " + tag)
    s = s.replace(old, new, 1)
    print("  poprawiono:", tag)
    zmiany += 1


def main():
    b = p.with_name(p.name + ".przed-kodpole.bak")
    if not b.exists():
        shutil.copy2(p, b)

    print("1) selektory pola kodu")
    podmien("""    'input[maxlength="1"]',
    'input[type="tel"]',
]""", """    'input[maxlength="1"]',
    'input[type="tel"]',
    'input[placeholder*="code" i]',
    'input[placeholder*="kod" i]',
]""", "placeholder kodu")

    print("2) kolejnosc stanu - kod przed imieniem")
    podmien('''JS_STAN = """() => {
    if (document.querySelector('#signup-name-input')) return 'imie';
    if (document.querySelector('#verification-code-input')) return 'kod';''',
            '''JS_STAN = """() => {
    if (document.querySelector('#verification-code-input, '
        + 'input[autocomplete="one-time-code"], '
        + 'input[placeholder*="code" i], input[placeholder*="kod" i]'))
        return 'kod';
    if (document.querySelector('#signup-name-input')) return 'imie';''',
            "stan kod")

    if zmiany:
        p.write_text(s, encoding="utf-8")
    py_compile.compile(p, doraise=True)
    print("browser.py: skladnia OK")


if __name__ == "__main__":
    main()
