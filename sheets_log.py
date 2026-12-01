import gspread
from google.oauth2.service_account import Credentials

import config

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
STATUSES = ("pending", "done", "geo_fail", "mail_timeout",
            "captcha", "submit_fail", "abandoned")


class SheetLog:
    def __init__(self, tab=None):
        creds = Credentials.from_service_account_file(config.SA_KEY_PATH, scopes=SCOPES)
        ksiazka = gspread.authorize(creds).open_by_key(config.SHEET_LOG_ID)
        self.ws = ksiazka.worksheet(tab or config.LOG_TAB)
        self.sum = ksiazka.worksheet(config.SUM_TAB)
        self._wiersze = None

    def _next_row(self):
        ostatni = 0
        for i, v in enumerate(self.ws.col_values(1), start=1):
            if str(v).strip():
                ostatni = i
        return max(ostatni + 1, config.FIRST_ROW)

    def _mapa(self):
        if self._wiersze is None:
            mapa = {}
            for i, v in enumerate(self.sum.col_values(1)[1:], start=2):
                v = str(v).strip()
                if v.isdigit():
                    mapa[int(v)] = i
            self._wiersze = mapa
        return self._wiersze

    def bump(self, nr):
        """Podnosi 'Nasze opinie' dla numeru targetu i sume kontrolna."""
        nr = int(nr)
        wiersz = self._mapa().get(nr)
        if wiersz is None:
            self._wiersze = None
            wiersz = self._mapa().get(nr)
        if wiersz is None:
            wiersz = nr + 2

        obecnie = self.sum.cell(wiersz, 7).value
        tekst = str(obecnie).strip() if obecnie is not None else ""
        try:
            n = int(tekst) if tekst not in ("", "-", "None") else 0
        except ValueError:
            n = 0
        self.sum.update_cell(wiersz, 7, n + 1)

        try:
            suma = self.sum.cell(4, 14, value_render_option="FORMULA").value
            if suma and not str(suma).startswith("="):
                self.sum.update_cell(4, 14, int(str(suma).strip()) + 1)
        except Exception:
            pass

    def start(self, p):
        row = self._next_row()
        self.ws.update("A" + str(row) + ":I" + str(row), [[
            p["data"], p["godzina"], p["name"], p["email"], p["strona"],
            p["text"], p["ip"], p["country_actual"], p["stars"],
        ]], value_input_option="RAW")
        self.ws.update("J" + str(row) + ":N" + str(row), [[
            "pending", "", "", p["nr"], p["rynek"],
        ]], value_input_option="RAW")
        return row

    def finish(self, rownum, status, error="", review_url=""):
        if status not in STATUSES:
            raise ValueError("zly status: " + status)
        self.ws.update("J" + str(rownum) + ":L" + str(rownum),
                       [[status, review_url, error]], value_input_option="RAW")

    def pending_rows(self):
        return [(i + 3, v) for i, v in enumerate(self.ws.col_values(10)[1:])
                if v == "pending"]
