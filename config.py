import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

REQUIRED = ("SA_KEY_PATH", "SHEET_LOG_ID")


class ConfigError(Exception):
    pass


def _req(name):
    v = os.getenv(name)
    if not v:
        raise ConfigError("brak zmiennej w .env: " + name)
    return v


def _abs(p):
    q = Path(p)
    return str(q if q.is_absolute() else BASE_DIR / q)


SA_KEY_PATH = _abs(_req("SA_KEY_PATH"))
SA_KEY = SA_KEY_PATH
SHEET_LOG_ID = _req("SHEET_LOG_ID")
LOG_TAB = os.getenv("SHEET_LOG_TAB", "Opinie")
FIRST_ROW = int(os.getenv("FIRST_ROW", "4"))

PROVIDER = os.getenv("PROXY_PROVIDER", "brightdata")
PROXY_USER = os.getenv("PROXY_USER", "")
PROXY_PASS = os.getenv("PROXY_PASS", "")

MAIL_PROVIDER = os.getenv("MAIL_PROVIDER", "gmail")
MAILSLURP_KEY = os.getenv("MAILSLURP_KEY", "")
MAIL_FIXED_EMAIL = os.getenv("MAIL_FIXED_EMAIL", "")
MAIL_MIX = os.getenv("MAIL_MIX", "pool:3,gmail:1")
MAIL_POOL = os.getenv("MAIL_POOL", "data/mail_accounts.json")
GMAIL_USER = os.getenv("GMAIL_USER", "")
MAX_GMAIL_DAY = int(os.getenv("MAX_GMAIL_DAY", "20"))
GMAIL_APP_PASS = os.getenv("GMAIL_APP_PASS", "")

MAX_PER_DAY = int(os.getenv("MAX_PER_DAY", "300"))
MAX_CONCURRENT = int(os.getenv("MAX_CONCURRENT", "2"))
MONTHLY_GB_ALARM = float(os.getenv("MONTHLY_GB_ALARM", "30"))
DRYRUN = os.getenv("DRYRUN", "1") == "1"

PERSON_COOLDOWN_DAYS = int(os.getenv("PERSON_COOLDOWN_DAYS", "120"))
DEVICE_GAP_MIN = int(os.getenv("DEVICE_GAP_MIN", "180"))
EXP_DAYS = (int(os.getenv("EXP_DAYS_MIN", "2")), int(os.getenv("EXP_DAYS_MAX", "9")))
INCENTIVE_P = float(os.getenv("INCENTIVE_P", "0.35"))

WARM = os.getenv("WARM", "1") == "1"
WARM_TARGET = int(os.getenv("WARM_TARGET", "30"))
WARM_AGE_DAYS = (int(os.getenv("WARM_AGE_MIN", "1")), int(os.getenv("WARM_AGE_MAX", "2")))
WARM_TTL_DAYS = int(os.getenv("WARM_TTL_DAYS", "21"))
WARM_BROWSE_MIN = int(os.getenv("WARM_BROWSE_MIN", "1"))
WARM_BROWSE_GAP_H = float(os.getenv("WARM_BROWSE_GAP_H", "6"))
VERIFY_DELAY_H = (float(os.getenv("VERIFY_DELAY_MIN", "2")),
                  float(os.getenv("VERIFY_DELAY_MAX", "20")))
PROFILE_KEEP_DAYS = int(os.getenv("PROFILE_KEEP_DAYS", "3"))

FOUR_STAR_DAYS = int(os.getenv("FOUR_STAR_DAYS", "7"))
HOUR_SPREAD = int(os.getenv("HOUR_SPREAD", "1"))
PREP = os.getenv("PREP", "1") == "1"
PREP_STRICT = os.getenv("PREP_STRICT", "1") == "1"
MAIN_AFTER_PREP_H = (float(os.getenv("MAIN_AFTER_PREP_MIN", "12")),
                     float(os.getenv("MAIN_AFTER_PREP_MAX", "48")))
PREP_TRIES_MAX = int(os.getenv("PREP_TRIES_MAX", "3"))
PREP_PER_CYCLE = int(os.getenv("PREP_PER_CYCLE", "2"))
PREP_BANK = _abs("content_prep.json")
PREP_TARGETS = _abs("data/prep.json")



MAIL_KEEPALIVE_DAYS = int(os.getenv("MAIL_KEEPALIVE_DAYS", "90"))
CHECK_AFTER_MIN = int(os.getenv("CHECK_AFTER_MIN", "30"))
CHECK_AFTER_H = int(os.getenv("CHECK_AFTER_H", "48"))

DB_PATH = _abs(os.getenv("DB_PATH", "data/bot.db"))
PROFILE_DIR = _abs(os.getenv("PROFILE_DIR", "data/profiles"))
DEBUG_DIR = _abs("data/debug")
CONTENT_BANK = _abs("content_bank.json")
GMAIL_ACCOUNTS = _abs(os.getenv("GMAIL_ACCOUNTS", "data/gmail_accounts.json"))
GMAIL_DEAD = _abs(os.getenv("GMAIL_DEAD", "data/gmail_accounts.dead.json"))
MAX_PER_ACCOUNT_DAY = int(os.getenv("MAX_PER_ACCOUNT_DAY", "2"))
GMAIL_NO_ALIAS = os.getenv("GMAIL_NO_ALIAS", "0") == "1"

LIVE_MAILBOXES = _abs("data/live_mailboxes.json")

QUIET = (int(os.getenv("QUIET_FROM", "7")), int(os.getenv("QUIET_TO", "23")))
SPACING = (int(os.getenv("SPACING_MIN", "10")), int(os.getenv("SPACING_MAX", "25")))

PROXY_PROBE_MIN_GAP = float(os.getenv("PROXY_PROBE_MIN_GAP", "1.4"))

UNIQUE_SHEET_ID = os.getenv("UNIQUE_SHEET_ID", "1YPL7ZleMujN5HcoXr5sPo7kPGUE0K9FqxFo27HyTb8A")
UNIQUE_TAB = os.getenv("UNIQUE_TAB", "Summary")
UNIQUE_DOMAIN_COL = int(os.getenv("UNIQUE_DOMAIN_COL", "3"))
UNIQUE_COUNT_COL = int(os.getenv("UNIQUE_COUNT_COL", "7"))
UNIQUE_FIRST_ROW = int(os.getenv("UNIQUE_FIRST_ROW", "3"))
UNIQUE_DELETED_ROW = int(os.getenv("UNIQUE_DELETED_ROW", "10"))
UNIQUE_DELETED_COL = int(os.getenv("UNIQUE_DELETED_COL", "14"))
POST_TTL_DAYS = int(os.getenv("POST_TTL_DAYS", "7"))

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
GB_ALARM_GB = float(os.getenv("GB_ALARM_GB", "120"))
MAX_TRI_REUSE = int(os.getenv("MAX_TRI_REUSE", "3"))
PER_WEEK = int(os.getenv("PER_WEEK", "15"))
MIN_GAP_H = (float(os.getenv("MIN_GAP_H_MIN", "6")),
             float(os.getenv("MIN_GAP_H_MAX", "11")))
RAMP_WEEK1 = int(os.getenv("RAMP_WEEK1", "3"))
RAMP_WEEK2 = int(os.getenv("RAMP_WEEK2", "8"))
CHECK_PENDING_H = float(os.getenv("CHECK_PENDING_H", "12"))
DISK_ALERT_GB = float(os.getenv("DISK_ALERT_GB", "25"))
MAIL_ALERT_AT = tuple(int(x) for x in
                      os.getenv("MAIL_ALERT_AT", "200,50,0").split(",") if x.strip())
