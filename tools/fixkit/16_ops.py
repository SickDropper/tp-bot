# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# 1. logi rotowane
(ROOT / "logsetup.py").write_text('''# -*- coding: utf-8 -*-
import logging
import logging.handlers
import sys
from pathlib import Path


def setup(level=logging.INFO):
    katalog = Path("logs")
    katalog.mkdir(exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    plik = logging.handlers.RotatingFileHandler(
        katalog / "bot.log", maxBytes=8 * 1024 * 1024, backupCount=5,
        encoding="utf-8")
    plik.setFormatter(fmt)
    konsola = logging.StreamHandler(sys.stdout)
    konsola.setFormatter(logging.Formatter("%(message)s"))
    root = logging.getLogger()
    root.setLevel(level)
    root.handlers[:] = [plik, konsola]
    return root


def get(name):
    return logging.getLogger(name)
''', encoding="utf-8")

# 2. build.py -> archiwum
b = ROOT / "build.py"
if b.exists():
    a = ROOT / "build_archive.py"
    a.write_text(
        '# -*- coding: utf-8 -*-\n'
        '"""ARCHIWUM. Snapshot generatora z listopada 2026 - NIE uruchamiaj\n'
        'z --force na dzisiejszym drzewie, nadpisze dzialajacy kod."""\n'
        + b.read_text(encoding="utf-8"), encoding="utf-8")
    b.unlink()

# 3. .env.example
e = ROOT / ".env.example"
s = e.read_text(encoding="utf-8")
if "RAMP_DAYS" not in s:
    s += '''
MAIL_MIX=pool:3,gmail:1
MAIL_POOL=data/mail_accounts.json
MAX_GMAIL_DAY=20
WARM_AGE_MIN=7
WARM_AGE_MAX=14
PROFILE_KEEP_DAYS=30
RAMP_DAYS=21
POST_CHECK_H=20
REVIEW_TIMEOUT=900
DWELL_MIN_S=45
TYPING_DELAY_MIN=25
TYPING_DELAY_MAX=60
READ_REVIEWS_MIN=1
READ_REVIEWS_MAX=3
RECHECK_DAYS_MIN=7
RECHECK_DAYS_MAX=30
GB_ALARM_GB=40
MAX_TRI_REUSE=3
'''
    e.write_text(s, encoding="utf-8")

print("logsetup.py, build -> build_archive.py, .env.example rozszerzony")
