# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / "config.py"
s = P.read_text(encoding="utf-8")

if "RAMP_DAYS" in s:
    raise SystemExit("config.py: juz latany")

s = s.replace(
    'PROXY_USER = os.getenv("PROXY_USER", "samuel77")\n'
    'PROXY_PASS = os.getenv("PROXY_PASS", "krJscQdFj1QezwBfwi19_activesince-10")',
    'PROXY_USER = os.getenv("PROXY_USER", "")\n'
    'PROXY_PASS = os.getenv("PROXY_PASS", "")')

s = s.replace('MAIL_FIXED_EMAIL = os.getenv("MAIL_FIXED_EMAIL", "")',
              'MAIL_FIXED_EMAIL = os.getenv("MAIL_FIXED_EMAIL", "")\n'
              'MAIL_MIX = os.getenv("MAIL_MIX", "pool:3,gmail:1")\n'
              'MAIL_POOL = os.getenv("MAIL_POOL", "data/mail_accounts.json")\n'
              'GMAIL_USER = os.getenv("GMAIL_USER", "")\n'
              'MAX_GMAIL_DAY = int(os.getenv("MAX_GMAIL_DAY", "20"))')

s = s.replace('WARM_AGE_DAYS = (int(os.getenv("WARM_AGE_MIN", "1")),\n'
              '                int(os.getenv("WARM_AGE_MAX", "2")))',
              'WARM_AGE_DAYS = (int(os.getenv("WARM_AGE_MIN", "7")),\n'
              '                int(os.getenv("WARM_AGE_MAX", "14")))')

s = s.replace('PROFILE_KEEP_DAYS = int(os.getenv("PROFILE_KEEP_DAYS", "3"))',
              'PROFILE_KEEP_DAYS = int(os.getenv("PROFILE_KEEP_DAYS", "30"))')

s += '''
RAMP_DAYS = int(os.getenv("RAMP_DAYS", "21"))
POST_CHECK_H = float(os.getenv("POST_CHECK_H", "20"))
REVIEW_TIMEOUT = int(os.getenv("REVIEW_TIMEOUT", "900"))
DWELL_MIN_S = float(os.getenv("DWELL_MIN_S", "45"))
TYPING_DELAY = (int(os.getenv("TYPING_DELAY_MIN", "25")),
                int(os.getenv("TYPING_DELAY_MAX", "60")))
READ_REVIEWS = (int(os.getenv("READ_REVIEWS_MIN", "1")),
                int(os.getenv("READ_REVIEWS_MAX", "3")))
RECHECK_DAYS = (int(os.getenv("RECHECK_DAYS_MIN", "7")),
                int(os.getenv("RECHECK_DAYS_MAX", "30")))
GB_ALARM_GB = float(os.getenv("GB_ALARM_GB", "40"))
MAX_TRI_REUSE = int(os.getenv("MAX_TRI_REUSE", "3"))
'''

P.write_text(s, encoding="utf-8")
print("config.py: parametry + koniec zaszytego proxy")
