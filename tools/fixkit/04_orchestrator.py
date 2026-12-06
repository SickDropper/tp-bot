# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / "orchestrator.py"
s = P.read_text(encoding="utf-8")

if "zostaw = False" in s and "await browser.signup(page, ident, code_task)" in s:
    raise SystemExit("orchestrator.py: juz latany")


def sub(old, new, tag):
    global s
    if old not in s:
        raise SystemExit("BLOK: " + tag)
    s = s.replace(old, new, 1)


# treść dostaje historię gwiazdek
sub('    body = content.pick(target, db.seen(), db.recent_stars(target["nr"]), rnd)',
    '    body = content.pick(target, db.seen(), db.recent_stars(target["nr"]), rnd,\n'
    '                        db.star_hist(target["nr"]))',
    "body hist")

# świeża ścieżka: profil zostaje, wpis verify, stan used
sub('''    ctx = None
    oid = None
    code_task = None
    try:''',
    '''    ctx = None
    oid = None
    code_task = None
    zostaw = False
    try:''',
    "zostaw")

sub('''        db.record_identity(target["nr"], ident, lease, market_key)
        try:
            await asyncio.to_thread(unique_log.bump, target["domain"], 1)''',
    '''        db.record_identity(target["nr"], ident, lease, market_key)
        db.verify_add(ident["id"], pid, ident["email"], url)
        db.warm_drop(ident["id"], "used")
        zostaw = True
        try:
            await asyncio.to_thread(unique_log.bump, target["domain"], 1)''',
    "verify_add fresh")

sub('''        try:
            await box.close()
        except Exception:
            pass
        shutil.rmtree(_profil(ident), ignore_errors=True)''',
    '''        try:
            await box.close()
        except Exception:
            pass
        if not zostaw:
            shutil.rmtree(_profil(ident), ignore_errors=True)''',
    "rmtree fresh")

# warm: po sukcesie skrzynka zostaje żywa
sub('''        db.verify_add(ident["id"], pid, ident["email"], url)
        zostaw = True''',
    '''        db.verify_add(ident["id"], pid, ident["email"], url)
        zostaw = True
        if ident.get("mail_kind") in ("pool", "gmail"):
            db.save_mail_cred(ident["email"], ident["mail_kind"],
                              password=ident.get("mail_pw"),
                              oauth=1 if ident.get("mail_kind") == "gmail" else 0,
                              host=ident.get("mail_host"),
                              account_id=ident.get("mail_id"))''',
    "warm mail cred")

P.write_text(s, encoding="utf-8")
print("orchestrator.py: verify w obu sciezkach, profil do potwierdzenia")
