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
    path = Path(p)
    return str(path if path.is_absolute() else BASE_DIR / path)


SA_KEY_PATH = _abs(_req("SA_KEY_PATH"))
SHEET_LOG_ID = _req("SHEET_LOG_ID")
LOG_TAB = os.getenv("SHEET_LOG_TAB", "Opinie")
SUM_TAB = os.getenv("SHEET_SUM_TAB", "Summary")
FIRST_ROW = 3

PROVIDER = os.getenv("PROXY_PROVIDER", "brightdata")
PROXY_USER = os.getenv("PROXY_USER", "")
PROXY_PASS = os.getenv("PROXY_PASS", "")

MAIL_PROVIDER = os.getenv("MAIL_PROVIDER", "mailtm")
MAILSLURP_KEY = os.getenv("MAILSLURP_KEY", "")
MAIL_FIXED_EMAIL = os.getenv("MAIL_FIXED_EMAIL", "")
GMAIL_USER = os.getenv("GMAIL_USER", "")
GMAIL_APP_PASS = os.getenv("GMAIL_APP_PASS", "")
MAIL_POOL = _abs(os.getenv("MAIL_POOL", "data/mail_accounts.json"))
GMAIL_ACCOUNTS = _abs(os.getenv("GMAIL_ACCOUNTS", "data/gmail_accounts.json"))

MAIL_WEIGHTS = {}
for _p in os.getenv("MAIL_MIX", "pool:3,gmail:1").split(","):
    if ":" in _p:
        _k, _w = _p.split(":", 1)
        MAIL_WEIGHTS[_k.strip()] = int(_w)
MAX_GMAIL_DAY = int(os.getenv("MAX_GMAIL_DAY", "5"))

MAX_PER_DAY = int(os.getenv("MAX_PER_DAY", "3"))
MAX_CONCURRENT = int(os.getenv("MAX_CONCURRENT", "3"))
MONTHLY_GB_ALARM = float(os.getenv("MONTHLY_GB_ALARM", "5"))
DRYRUN = os.getenv("DRYRUN", "1") == "1"

DB_PATH = _abs(os.getenv("DB_PATH", "data/bot.db"))
PROFILE_DIR = _abs("data/profiles")
DEBUG_DIR = _abs("data/debug")
CONTENT_BANK = _abs("content_bank.json")

QUIET = (int(os.getenv("QUIET_FROM", "7")), int(os.getenv("QUIET_TO", "23")))
SPACING = (int(os.getenv("SPACING_MIN", "900")), int(os.getenv("SPACING_MAX", "5400")))

PROXY_PROBE_MIN_GAP = float(os.getenv("PROXY_PROBE_MIN_GAP", "1.4"))
