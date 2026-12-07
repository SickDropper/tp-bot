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


podmien("db.py",
        '"SELECT * FROM posts WHERE state=\'posted\' AND check_at<=?"',
        '"SELECT * FROM posts WHERE state IN (\'posted\',\'visible\') AND check_at<=?"',
        "pending_checks")

podmien("config.py",
        "FIRST_ROW = 4",
        'FIRST_ROW = int(os.getenv("FIRST_ROW", "4"))',
        "FIRST_ROW z env")

podmien("sheets_log.py",
        "        return [(i + 4, v) for i, v in enumerate(self.ws.col_values(10)[3:])",
        "        start = config.FIRST_ROW - 1\n"
        "        return [(i + config.FIRST_ROW, v)\n"
        "                for i, v in enumerate(self.ws.col_values(10)[start:])",
        "pending_rows FIRST_ROW")

podmien(".env.example",
        "SHEET_LOG_TAB=Opinie",
        "SHEET_LOG_TAB=Opinie\nFIRST_ROW=4",
        "env FIRST_ROW")

README = [
    "# tp-bot",
    "",
    "Bot dodający opinie na Trustpilot z arkusza. Jeden target = jedna tożsamość",
    "= jedno IP = jedna opinia. Powtórki po 5-18 dniach, zawsze z nowej tożsamości.",
    "",
    "## Setup",
    "",
    "1. `python -m venv .venv`",
    "2. `.venv\\Scripts\\activate`",
    "3. `python -m pip install -r requirements.txt`",
    "4. `patchright install chromium`",
    "5. `copy .env.example .env` i uzupełnij `SHEET_LOG_ID`, `PROXY_USER`, `PROXY_PASS`",
    "6. Klucz konta serwisowego do `data/keys/sa.json`",
    "7. Udostępnij arkusz \"Opinie\" adresowi `client_email` jako Edytor",
    "8. Nagłówki w wierszu 3, dane od wiersza 4. Inaczej? ustaw `FIRST_ROW` w `.env`",
    "9. `python -m tools.fixkit.schema_check` musi dać `schemat OK`",
    "",
    "## Kolumny arkusza źródłowego",
    "",
    "`Nr`, `Rynek`, `Link do napisania recenzji`, `Strona e-recepty`,",
    "`Profil Trustpilot`, `Opis Trustpilot`, `Uwagi`, `CORE`",
    "",
    "Wiersze z `Uwagi = nie live` są pomijane.",
    "",
    "## Walidacja",
    "",
    "```",
    "python -m tools.mailcheck",
    "python -m tools.ipcheck --country pl --n 30",
    "python -m tools.fpcheck --country pl --n 20",
    "python -m tools.logcheck",
    "python -m tools.freshcheck --nr 1 --n 3",
    "python -m tools.dryrun --nr 1",
    "```",
    "",
    "## Start",
    "",
    "`DRYRUN=0` w `.env`, potem `start3.bat`.",
]
(ROOT / "README.md").write_text("\n".join(README) + "\n", encoding="utf-8")
zmiany += 1
print("  poprawiono: README")

print("\nzmian:", zmiany)
