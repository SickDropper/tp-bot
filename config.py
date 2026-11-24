import os
from dotenv import load_dotenv

load_dotenv()

SA_KEY = os.environ["SA_KEY_PATH"]
SHEET_LOG_ID = os.environ["SHEET_LOG_ID"]
LOG_TAB = os.getenv("SHEET_LOG_TAB", "Opinie")
FIRST_ROW = 3
PROVIDER = os.getenv("PROXY_PROVIDER", "brightdata")
PROXY_USER = os.getenv("PROXY_USER", "")
PROXY_PASS = os.getenv("PROXY_PASS", "")
MAIL_PROVIDER = os.getenv("MAIL_PROVIDER", "mailtm")
MAILSLURP_KEY = os.getenv("MAILSLURP_KEY", "")
MAIL_FIXED_EMAIL = os.getenv("MAIL_FIXED_EMAIL", "")
GMAIL_USER = os.getenv("GMAIL_USER", "")
GMAIL_APP_PASS = os.getenv("GMAIL_APP_PASS", "")
MAX_PER_DAY = int(os.getenv("MAX_PER_DAY", "3"))
MAX_CONCURRENT = int(os.getenv("MAX_CONCURRENT", "3"))
MONTHLY_GB_ALARM = float(os.getenv("MONTHLY_GB_ALARM", "5"))
DRYRUN = os.getenv("DRYRUN", "1") == "1"
DB_PATH = os.getenv("DB_PATH", "data/bot.db")
PROFILE_DIR = "data/profiles"
QUIET = (7, 23)
SPACING = (int(os.getenv("SPACING_MIN", "900")), int(os.getenv("SPACING_MAX", "5400")))
