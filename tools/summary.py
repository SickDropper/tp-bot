# -*- coding: utf-8 -*-
import asyncio

import gspread
from google.oauth2.service_account import Credentials

import config
from targets import load

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
HEAD = ["Nr", "Marka", "Domena", "Rynek", "Nasze opinie", "Wszystkie opinie",
        "Od użytkowników", "Średnia", "Średnia bez naszych", "Aktualizacja"]
KPI = [
    ("Wszystkie opinie razem", '=IFERROR(SUM($F$3:$F$122);"")'),
    ("Nasze opinie", '=IFERROR(SUM($E$3:$E$122);"")'),
    ("Od użytkowników", '=IFERROR(SUM($G$3:$G$122);"")'),
    ("Średnia wszystkich (ważona)",
     '=IFERROR(SUMPRODUCT(N($F$3:$F$122);N($H$3:$H$122))/SUM(N($F$3:$F$122));"")'),
    ("Średnia bez naszych",
     '=IFERROR(SUMPRODUCT(N($G$3:$G$122);N($I$3:$I$122))/SUM(N($G$3:$G$122));"")'),
    ("Średnia po profilach", '=IFERROR(AVERAGE($H$3:$H$122);"")'),
    ("Profili z opiniami", '=COUNTIF($F$3:$F$122;">0")'),
]


def ensure(sh, title, headers):
    try:
        ws = sh.worksheet(title)
        ws.clear()
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(title=title, rows=200, cols=12)
    ws.update([headers], "A2", value_input_option="USER_ENTERED")
    return ws


async def main():
    creds = Credentials.from_service_account_file(config.SA_KEY, scopes=SCOPES)
    sh = gspread.authorize(creds).open_by_key(config.SHEET_LOG_ID)

    titles = [w.title for w in sh.worksheets()]
    if "Dane" not in titles:
        sh.add_worksheet(title="Dane", rows=200, cols=6)
        sh.worksheet("Dane").update(
            [["Nr", "Domena", "Wszystkie", "Średnia", "Aktualizacja"]], "A2")

    ws = ensure(sh, "Summary", HEAD)
    sh.reorder_worksheets(
        [sh.worksheet("Summary")] + [w for w in sh.worksheets() if w.title != "Summary"])

    targets = sorted([t for t in await load() if t.get("profile")], key=lambda x: x["nr"])
    rows = []
    for i, t in enumerate(targets, start=3):
        rows.append([
            t["nr"],
            t.get("brand") or t.get("marka") or t["domain"],
            t["domain"],
            t["market_key"],
            f'=IFERROR(COUNTIFS(Opinie!$M:$M;$A{i};Opinie!$J:$J;"done");0)',
            f'=IFERROR(INDEX(Dane!$C:$C;MATCH($A{i};Dane!$A:$A;0));"")',
            f'=IFERROR(IF($F{i}="";"";$F{i}-$E{i});"")',
            f'=IFERROR(INDEX(Dane!$D:$D;MATCH($A{i};Dane!$A:$A;0));"")',
            f'=IFERROR(IF(OR($G{i}="";$G{i}<=0);"";($F{i}*$H{i}-SUMIFS(Opinie!$I:$I;Opinie!$M:$M;$A{i};Opinie!$J:$J;"done"))/$G{i});"")',
            f'=IFERROR(INDEX(Dane!$E:$E;MATCH($A{i};Dane!$A:$A;0));"")',
        ])
    ws.update(rows, "A3", value_input_option="USER_ENTERED")

    for j, (label, formula) in enumerate(KPI, start=3):
        ws.update([[label, formula]], f"L{j}", value_input_option="USER_ENTERED")
    print("gotowe:", len(rows), "wierszy")


if __name__ == "__main__":
    asyncio.run(main())
