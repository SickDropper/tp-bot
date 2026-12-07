# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
zmiany = 0


def podmien(path, old, new, tag):
    global zmiany
    p = ROOT / path
    s = p.read_text(encoding="utf-8")
    if old not in s:
        print("  pomijam (brak bloku):", tag)
        return
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    zmiany += 1
    print("  poprawiono:", tag)


podmien(".env.example", "FIRST_ROW=4", "FIRST_ROW=2", "env.example 2")
podmien("README.md",
        "8. Nagłówki w wierszu 3, dane od wiersza 4. Inaczej? ustaw `FIRST_ROW` w `.env`",
        "8. Nagłówki w wierszu 1, dane od wiersza 2. Inaczej? ustaw `FIRST_ROW` w `.env`",
        "README wiersze")

env = ROOT / ".env"
if env.exists():
    s = env.read_text(encoding="utf-8")
    if "FIRST_ROW=" in s:
        linie = []
        for l in s.splitlines():
            linie.append("FIRST_ROW=2" if l.startswith("FIRST_ROW=") else l)
        env.write_text("\n".join(linie) + "\n", encoding="utf-8")
        print("  poprawiono: .env FIRST_ROW=2")
    else:
        env.write_text(s.rstrip("\n") + "\nFIRST_ROW=2\n", encoding="utf-8")
        print("  dopisano: .env FIRST_ROW=2")
    zmiany += 1
else:
    print("  UWAGA: brak .env")

(ROOT / "tools" / "fixkit" / "close_old_verify.py").write_text(
    "# -*- coding: utf-8 -*-\n"
    "import db\n\n"
    "c = db.conn()\n"
    "n = c.execute(\"UPDATE verify_queue SET state='gone',\"\n"
    "              \" note='brak danych skrzynki' WHERE state='wait'\"\n"
    "              \" AND mail NOT IN (SELECT email FROM mail_store)\").rowcount\n"
    "c.commit()\n"
    "print('zamkniete:', n)\n", encoding="utf-8")
zmiany += 1
print("  dodano: close_old_verify.py")

print("\nzmian:", zmiany)
