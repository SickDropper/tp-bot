# -*- coding: utf-8 -*-
"""Diagnostyka arkusza: env, klucz, udostepnienie, zapis i odczyt testowy."""
import json
from pathlib import Path

import config

TEST = ["TEST", "00:00", "Jan Test", "test@example.com", "test.pl",
        "wiersz kontrolny", "0.0.0.0", "pl", "5"]


def main():
    print("SHEET_LOG_ID:", config.SHEET_LOG_ID)
    print("SHEET_LOG_TAB:", config.LOG_TAB)
    print("FIRST_ROW:", config.FIRST_ROW)

    sciezka = Path(getattr(config, "SA_KEY_PATH", "") or getattr(config, "SA_KEY", ""))
    print("klucz:", sciezka, "| istnieje:", sciezka.exists())
    if not sciezka.exists():
        print("BRAK KLUCZA - ustaw SA_KEY_PATH w .env")
        return

    dane = json.loads(sciezka.read_text("utf-8"))
    print("client_email:", dane.get("client_email"))
    print("project_id:", dane.get("project_id"))

    try:
        from sheets_log import SheetLog
        log = SheetLog()
    except Exception as e:
        print("BLAD OTWARCIA:", type(e).__name__, str(e)[:300])
        print("Najczestsze przyczyny: arkusz nieudostepniony dla client_email"
              " (prawa edycji) albo zly SHEET_LOG_ID / SHEET_LOG_TAB.")
        return

    try:
        kol = log.ws.col_values(1)
        print("wierszy w kolumnie A:", len(kol), "| ostatni:", kol[-1] if kol else "-")
    except Exception as e:
        print("BLAD ODCZYTU:", type(e).__name__, str(e)[:200])
        return

    try:
        row = log.start({"data": TEST[0], "godzina": TEST[1], "name": TEST[2],
                         "email": TEST[3], "strona": TEST[4], "text": TEST[5],
                         "ip": TEST[6], "country_actual": TEST[7], "stars": TEST[8],
                         "nr": 0, "rynek": "PL"})
        print("zapisano wiersz testowy:", row)
        log.finish(row, "done", "", "https://przyklad.test")
        print("status done zapisany - arkusz dziala")
    except Exception as e:
        print("BLAD ZAPISU:", type(e).__name__, str(e)[:200])


if __name__ == "__main__":
    main()
