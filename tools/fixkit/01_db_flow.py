# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / "db.py"
s = P.read_text(encoding="utf-8")

if "def mark_confirmed" in s:
    raise SystemExit("db.py: juz latany")


def sub(old, new, tag):
    global s
    if old not in s:
        raise SystemExit("BLOK: " + tag)
    s = s.replace(old, new, 1)


# 1. usunieta opinia wraca do banku takze w `seen`
sub('def mark_deleted(nr, h, post_id):\n    drop_hash(nr, h)\n',
    'def mark_deleted(nr, h, post_id):\n    drop_hash(nr, h)\n'
    '    conn().execute("DELETE FROM seen WHERE h=?", (h,))\n',
    "mark_deleted")

# 2. widocznosc nie liczy do capa; liczy potwierdzenie
sub('''def mark_visible(nr, post_id):
    row = conn().execute("SELECT done_count, cap FROM targets_state WHERE nr=?",
                         (nr,)).fetchone()
    if not row:
        return
    n = row["done_count"] + 1
    state = "done" if n >= row["cap"] else "active"
    conn().execute("UPDATE targets_state SET done_count=?, state=? WHERE nr=?",
                   (n, state, nr))
    conn().execute("INSERT INTO reviews(nr,done_at) VALUES(?,?)", (nr, now()))
    conn().execute("UPDATE posts SET state='visible', checked_at=? WHERE id=?",
                   (now(), post_id))
    conn().commit()
''',
    '''def mark_visible(nr, post_id):
    """Opinia widoczna, ale jeszcze niepotwierdzona. Do capa nie liczy."""
    conn().execute("UPDATE posts SET state='visible', checked_at=? WHERE id=?",
                   (now(), post_id))
    conn().commit()


def mark_confirmed(nr, post_id):
    """Potwierdzona linkiem z maila. Dopiero teraz liczy sie do capa."""
    row = conn().execute("SELECT confirmed_at FROM posts WHERE id=?",
                         (post_id,)).fetchone()
    if row and row["confirmed_at"]:
        return
    t = conn().execute("SELECT done_count, cap FROM targets_state WHERE nr=?",
                       (nr,)).fetchone()
    if not t:
        return
    n = t["done_count"] + 1
    conn().execute("UPDATE posts SET state='visible', confirmed_at=?, checked_at=?"
                   " WHERE id=?", (now(), now(), post_id))
    conn().execute("INSERT INTO reviews(nr,done_at) VALUES(?,?)", (nr, now()))
    if n >= t["cap"]:
        conn().execute("UPDATE targets_state SET done_count=?, state='done'"
                       " WHERE nr=?", (n, nr))
    else:
        conn().execute("UPDATE targets_state SET done_count=? WHERE nr=?", (n, nr))
    conn().commit()
    schedule_next(nr)
''',
    "mark_visible")

# 3. usuniecie potwierdzonej opinii cofa licznik
sub('''    conn().execute("UPDATE targets_state SET state='active' WHERE nr=?"
                   " AND state='done' AND done_count < cap", (nr,))''',
    '''    conf = conn().execute("SELECT confirmed_at FROM posts WHERE id=?",
                          (post_id,)).fetchone()
    if conf and conf["confirmed_at"]:
        conn().execute("UPDATE targets_state SET done_count=MAX(done_count-1,0)"
                       " WHERE nr=?", (nr,))
    conn().execute("UPDATE targets_state SET state='active' WHERE nr=?"
                   " AND state='done' AND done_count < cap", (nr,))''',
    "mark_deleted licznik")

# 4. notowanie wyslania: krotki odstep kontrolny + licznik tygodnia
sub('''    n = (row["posted_count"] if row else 0) + 1
    days = 0.85 + random.uniform(0, 0.3)
    nxt = (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()
    conn().execute(
        "UPDATE targets_state SET posted_count=?, last_done_at=?, next_due_at=?"
        " WHERE nr=?", (n, now(), nxt, nr))''',
    '''    n = (row["posted_count"] if row else 0) + 1
    nxt = (datetime.now(timezone.utc)
           + timedelta(hours=config.POST_CHECK_H)).isoformat()
    conn().execute(
        "UPDATE targets_state SET posted_count=?, last_done_at=?, next_due_at=?,"
        " done_week=COALESCE(done_week,0)+1 WHERE nr=?",
        (n, now(), nxt, nr))''',
    "note_posted")

# 5. tygodniowy reset + ramp w due_targets
sub('''    c.execute("UPDATE targets_state SET state='active' WHERE state='quarantined'"
              " AND nr IN (SELECT target FROM quarantine WHERE until<=?)", (now(),))
    c.commit()
    rows = c.execute(
        "SELECT nr, hour_pref FROM targets_state WHERE state='active'"
        " AND next_due_at<=? ORDER BY next_due_at LIMIT ?",
        (now(), limit * 4)).fetchall()''',
    '''    c.execute("UPDATE targets_state SET state='active' WHERE state='quarantined'"
              " AND nr IN (SELECT target FROM quarantine WHERE until<=?)", (now(),))
    tydz = _week_key()
    c.execute("UPDATE targets_state SET week_start=?, done_week=0,"
              " state=CASE WHEN state='done' THEN 'active' ELSE state END"
              " WHERE week_start IS NULL OR week_start<>?", (tydz, tydz))
    c.commit()
    ramp = (datetime.now(timezone.utc)
            - timedelta(days=config.RAMP_DAYS)).isoformat()
    rows = c.execute(
        "SELECT nr, hour_pref FROM targets_state WHERE state='active'"
        " AND next_due_at<=? AND COALESCE(done_week,0) <"
        "   (CASE WHEN COALESCE(first_seen,'') > ? THEN 1 ELSE 99 END)"
        " ORDER BY next_due_at LIMIT ?",
        (now(), ramp, limit * 4)).fetchall()''',
    "due_targets")

# 6. seed ustawia first_seen
sub('''            (t["nr"], t.get("cap", 10),
             (datetime.now(timezone.utc) + timedelta(days=offset)).isoformat(),
             random.randint(lo, max(lo, hi - 1))))''',
    '''            (t["nr"], t.get("cap", 10),
             (datetime.now(timezone.utc) + timedelta(days=offset)).isoformat(),
             random.randint(lo, max(lo, hi - 1))))''',
    "seed noop")
sub('"INSERT OR IGNORE INTO targets_state(nr,cap,next_due_at,hour_pref)"\n'
    '            " VALUES(?,?,?,?)",',
    '"INSERT OR IGNORE INTO targets_state(nr,cap,next_due_at,hour_pref,first_seen)"\n'
    '            " VALUES(?,?,?,?,?)",',
    "seed insert")
sub('             random.randint(lo, max(lo, hi - 1))))\n',
    '             random.randint(lo, max(lo, hi - 1)), now()))\n',
    "seed arg")

# 7. assert_fresh: takze konta warm i nazwiska
sub('''def assert_fresh(nr, ident, lease, window=5):
    pula = ident.get("mail_kind") == "pool"
    for r in last_identities(nr, window):''',
    '''def assert_fresh(nr, ident, lease, window=5):
    pula = ident.get("mail_kind") == "pool"
    for w in conn().execute(
            "SELECT device_id, email_domain FROM identities"
            " WHERE target_nr=? AND state IN ('warm','used')", (nr,)):
        if w["device_id"] == ident["device"]["id"]:
            raise Stale("warm device " + ident["device"]["id"])
        if not pula and w["email_domain"] == ident.get("email_domain"):
            raise Stale("warm mail " + str(ident.get("email_domain")))
    for r in last_identities(nr, window):''',
    "assert_fresh")

# 8. nowe funkcje na koncu
s += '''

def pick_mail_cred(email):
    return conn().execute("SELECT * FROM mail_store WHERE email=? AND dead_at IS NULL",
                          (email,)).fetchone()


def save_mail_cred(email, provider, password=None, oauth=0, host=None,
                   account_id=None):
    until = (datetime.now(timezone.utc)
             + timedelta(days=config.MAIL_KEEPALIVE_DAYS)).isoformat()
    conn().execute(
        "INSERT INTO mail_store(email,provider,password,oauth,host,account_id,"
        "until,created_at) VALUES(?,?,?,?,?,?,?,?)"
        " ON CONFLICT(email) DO UPDATE SET provider=excluded.provider,"
        "password=excluded.password,oauth=excluded.oauth,host=excluded.host,"
        "account_id=excluded.account_id,until=excluded.until,dead_at=NULL",
        (email, provider, password, oauth, host, account_id, until, now()))
    conn().commit()


def mail_alive(email):
    r = conn().execute("SELECT until, dead_at FROM mail_store WHERE email=?",
                       (email,)).fetchone()
    if not r or r["dead_at"]:
        return False
    return (r["until"] or "") > now()


def star_hist(nr, days=45):
    cut = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    out = {}
    for r in conn().execute(
            "SELECT stars, COUNT(*) c FROM posts WHERE nr=? AND at>=?"
            " AND state<>'deleted' AND stars IS NOT NULL GROUP BY stars",
            (nr, cut)):
        out[r["stars"]] = r["c"]
    return out


def gb_add(mb):
    day = datetime.now(timezone.utc).date().isoformat()
    conn().execute("INSERT INTO gb_usage(day,mb) VALUES(?,?)"
                   " ON CONFLICT(day) DO UPDATE SET mb=mb+excluded.mb", (day, mb))
    conn().commit()


def gb_month():
    first = datetime.now(timezone.utc).date().replace(day=1).isoformat()
    r = conn().execute("SELECT COALESCE(SUM(mb),0) s FROM gb_usage WHERE day>=?",
                       (first,)).fetchone()
    return r["s"] / 1024.0


def mail_keepalive(limit=20):
    return conn().execute(
        "SELECT * FROM mail_store WHERE dead_at IS NULL AND until<=? LIMIT ?",
        (now(), limit)).fetchall()
'''

P.write_text(s, encoding="utf-8")
print("db.py: harmonogram, cap po potwierdzeniu, bank/ski, mail_store, GB")
