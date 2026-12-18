# -*- coding: utf-8 -*-
"""Szuka maili po dacie (nie po UNSEEN), odrzuca kody starsze niz 20 min.

python napraw_since.py
"""
import py_compile
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
p = ROOT / "mailbox.py"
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
    b = p.with_name(p.name + ".przed-since.bak")
    if not b.exists():
        shutil.copy2(p, b)

    print("1) szukanie po dacie")
    podmien('''                ids = self._ids(box, '(UNSEEN FROM "trustpilot"'
                                ' SUBJECT "Log in")')
                if not ids:
                    ids = self._ids(box, '(UNSEEN FROM "trustpilot")')
                if not ids:
                    ids = self._ids(box, "UNSEEN")''',
            '''                data = (datetime.now(timezone.utc)
                        - timedelta(days=1)).strftime("%d-%b-%Y")
                ids = self._ids(box, '(FROM "trustpilot" SINCE ' + data + ')')
                if not ids:
                    ids = self._ids(box, "UNSEEN")''', "szukanie po dacie")

    print("2) odrzucanie starych kodow")
    podmien('''                    temat = parsed.get("Subject") or ""
                    mt = re.search(''',
            '''                    import email.utils as _eu
                    try:
                        wyslano = _eu.parsedate_to_datetime(
                            parsed.get("Date") or "")
                        if (datetime.now(timezone.utc)
                                - wyslano).total_seconds() > 1200:
                            continue
                    except Exception:
                        pass
                    temat = parsed.get("Subject") or ""
                    mt = re.search(''', "swiezosc kodu")

    if zmiany:
        p.write_text(s, encoding="utf-8")
    py_compile.compile(p, doraise=True)
    print("mailbox.py: skladnia OK")


if __name__ == "__main__":
    main()
