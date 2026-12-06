# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / "sheets_log.py"
s = P.read_text(encoding="utf-8")

if "verify_request" in s:
    raise SystemExit("sheets_log.py: juz latany")

s = s.replace('''STATUSES = ("pending", "done", "geo_fail", "mail_timeout", "captcha",
            "submit_fail", "abandoned", "wrong_target", "deleted")''',
'''STATUSES = ("pending", "done", "geo_fail", "mail_timeout", "captcha",
            "submit_fail", "abandoned", "wrong_target", "deleted",
            "verify_request", "confirmed")''')

P.write_text(s, encoding="utf-8")
print("sheets_log.py: statusy verify_request/confirmed")
