import gspread
from google.oauth2.service_account import Credentials

import config

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
STATUSES = ("pending", "done", "geo_fail", "mail_timeout", "captcha",
            "submit_fail", "abandoned", "wrong_target", "deleted")


def _g(p, *keys, default=""):
    for k in keys:
        v = p.get(k)
        if v not in (None, ""):
            return v
    return default


class SheetLog:
    def __init__(self, tab=None):
        creds = Credentials.from_service_account_file(config.SA_KEY, scopes=SCOPES)
        self.ws = gspread.authorize(creds).open_by_key(config.SHEET_LOG_ID) \
            .worksheet(tab or config.LOG_TAB)

    def _next_row(self):
        vals = self.ws.get_all_values()
        ostatni = len(vals)
        try:
            import db
            r = db.conn().execute("SELECT MAX(rownum) m FROM outbox").fetchone()
            if r and r["m"]:
                ostatni = max(ostatni, r["m"])
        except Exception:
            pass
        return max(ostatni + 1, config.FIRST_ROW)

    def start(self, p):
        row = self._next_row()
        at = str(p.get("at") or "")
        data = at[:10] if len(at) >= 10 else str(p.get("data", ""))
        godz = at[11:16] if len(at) >= 16 else str(p.get("godzina", ""))
        vals = [
            data,
            godz,
            _g(p, "imie", "name"),
            _g(p, "email"),
            _g(p, "domena", "strona"),
            _g(p, "tresc", "text"),
            _g(p, "ip"),
            _g(p, "country_actual", "kraj"),
            _g(p, "gwiazdki", "stars", default=5),
            str(p.get("status") or "pending"),
            _g(p, "review_url"),
            _g(p, "uwagi", "error"),
            _g(p, "nr", default=0),
            _g(p, "rynek"),
        ]
        self.ws.update("A" + str(row) + ":N" + str(row), [vals],
                       value_input_option="RAW")
        return row

    def finish(self, rownum, status, error="", review_url=""):
        if status not in STATUSES:
            status = "pending"
        self.ws.update("J" + str(rownum) + ":L" + str(rownum),
                       [[status, review_url, error]],
                       value_input_option="RAW")

    def pending_rows(self):
        return [(i + 4, v) for i, v in enumerate(self.ws.col_values(10)[3:])
                if v == "pending"]
