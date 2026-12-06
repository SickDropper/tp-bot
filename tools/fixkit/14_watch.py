# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / "tools" / "watch.py"
s = P.read_text(encoding="utf-8")

if "mail_keepalive" in s:
    raise SystemExit("watch.py: juz latany")

s = s.replace('''def _live():
    try:
        with open(config.LIVE_MAILBOXES, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []''',
'''def _live():
    out = []
    try:
        with open(config.LIVE_MAILBOXES, encoding="utf-8") as f:
            out = json.load(f)
    except Exception:
        out = []
    znane = {r.get("address") for r in out}
    for r in db.mail_keepalive(50):
        if r["email"] in znane:
            continue
        out.append({"address": r["email"], "password": r["password"],
                    "provider": "mailtm" if r["provider"] != "gmail" else "gmail",
                    "until": r["until"]})
    return out''')

s = s.replace('''    async with httpx.AsyncClient(timeout=30) as c:''',
'''    db.gb_add(0)
    async with httpx.AsyncClient(timeout=30) as c:''')

P.write_text(s, encoding="utf-8")
print("watch.py: mail_store jako zrodlo, takze konta bez pliku live")
