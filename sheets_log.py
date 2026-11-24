import gspread
from google.oauth2.service_account import Credentials

import config

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
STATUSES = ("pending", "done", "geo_fail", "mail_timeout",
            "captcha", "submit_fail", "abandoned")


class SheetLog:
    def __init__(self, tab=None):
        creds = Credentials.from_service_account_file(config.SA_KEY, scopes=SCOPES)
        self.ws = gspread.authorize(creds).open_by_key(config.SHEET_LOG_ID) \
            .worksheet(tab or config.LOG_TAB)

    def _next_row(self):
        return max(len(self.ws.col_values(1)) + 1, config.FIRST_ROW)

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
        return [(i + 2, v) for i, v in enumerate(self.ws.col_values(10)[1:])
                if v == "pending"]
