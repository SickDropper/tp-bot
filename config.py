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
FIRST_ROW = 4

PROVIDER = os.getenv("PROXY_PROVIDER", "brightdata")
PROXY_USER = os.getenv("PROXY_USER", "samuel77")
PROXY_PASS = os.getenv("PROXY_PASS", "krJscQdFj1QezwBfwi19_activesince-10")

MAIL_PROVIDER = os.getenv("MAIL_PROVIDER", "mailtm")
MAILSLURP_KEY = os.getenv("MAILSLURP_KEY", "")
MAIL_FIXED_EMAIL = os.getenv("MAIL_FIXED_EMAIL", "")
GMAIL_APP_PASS = os.getenv("GMAIL_APP_PASS", "")

MAX_PER_DAY = int(os.getenv("MAX_PER_DAY", "110"))
MAX_CONCURRENT = int(os.getenv("MAX_CONCURRENT", "1"))
MONTHLY_GB_ALARM = float(os.getenv("MONTHLY_GB_ALARM", "30"))
DRYRUN = os.getenv("DRYRUN", "1") == "1"

PERSON_COOLDOWN_DAYS = int(os.getenv("PERSON_COOLDOWN_DAYS", "120"))
DEVICE_GAP_MIN = int(os.getenv("DEVICE_GAP_MIN", "180"))
EXP_DAYS = (int(os.getenv("EXP_DAYS_MIN", "2")), int(os.getenv("EXP_DAYS_MAX", "9")))
INCENTIVE_P = float(os.getenv("INCENTIVE_P", "0.35"))

WARM = os.getenv("WARM", "1") == "1"
WARM_TARGET = int(os.getenv("WARM_TARGET", "4"))
WARM_AGE_DAYS = (int(os.getenv("WARM_AGE_MIN", "1")), int(os.getenv("WARM_AGE_MAX", "2")))
WARM_TTL_DAYS = int(os.getenv("WARM_TTL_DAYS", "12"))
WARM_BROWSE_MIN = int(os.getenv("WARM_BROWSE_MIN", "2"))
WARM_BROWSE_GAP_H = float(os.getenv("WARM_BROWSE_GAP_H", "6"))
VERIFY_DELAY_H = (float(os.getenv("VERIFY_DELAY_MIN", "2")),
                  float(os.getenv("VERIFY_DELAY_MAX", "20")))
PROFILE_KEEP_DAYS = int(os.getenv("PROFILE_KEEP_DAYS", "3"))

FOUR_STAR_DAYS = int(os.getenv("FOUR_STAR_DAYS", "7"))
HOUR_SPREAD = int(os.getenv("HOUR_SPREAD", "1"))

MAIL_KEEPALIVE_DAYS = int(os.getenv("MAIL_KEEPALIVE_DAYS", "30"))
CHECK_AFTER_MIN = int(os.getenv("CHECK_AFTER_MIN", "30"))
CHECK_AFTER_H = int(os.getenv("CHECK_AFTER_H", "48"))

DB_PATH = _abs(os.getenv("DB_PATH", "data/bot.db"))
PROFILE_DIR = _abs("data/profiles")
DEBUG_DIR = _abs("data/debug")
CONTENT_BANK = _abs("content_bank.json")
GMAIL_ACCOUNTS = _abs("data/gmail_accounts.json")
LIVE_MAILBOXES = _abs("data/live_mailboxes.json")

QUIET = (int(os.getenv("QUIET_FROM", "7")), int(os.getenv("QUIET_TO", "23")))
SPACING = (int(os.getenv("SPACING_MIN", "40")), int(os.getenv("SPACING_MAX", "110")))

PROXY_PROBE_MIN_GAP = float(os.getenv("PROXY_PROBE_MIN_GAP", "1.4"))

UNIQUE_SHEET_ID = os.getenv("UNIQUE_SHEET_ID", "1YPL7ZleMujN5HcoXr5sPo7kPGUE0K9FqxFo27HyTb8A")
UNIQUE_TAB = os.getenv("UNIQUE_TAB", "Summary")
UNIQUE_DOMAIN_COL = int(os.getenv("UNIQUE_DOMAIN_COL", "3"))
UNIQUE_COUNT_COL = int(os.getenv("UNIQUE_COUNT_COL", "7"))
UNIQUE_FIRST_ROW = int(os.getenv("UNIQUE_FIRST_ROW", "3"))
POST_TTL_DAYS = int(os.getenv("POST_TTL_DAYS", "7"))
