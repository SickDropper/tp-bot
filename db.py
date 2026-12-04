import json, os, random, sqlite3
from datetime import datetime, timedelta, timezone

from config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS identities (
  id TEXT PRIMARY KEY, target_nr INTEGER, cc TEXT, device_id TEXT,
  seed TEXT, canvas_seed INTEGER, canvas_hash TEXT, ip TEXT, email TEXT,
  email_domain TEXT,
  state TEXT NOT NULL DEFAULT 'new', created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS leases (
  ip TEXT PRIMARY KEY, country TEXT NOT NULL, asn TEXT NOT NULL,
  identity_id TEXT UNIQUE, country_actual TEXT,
  state TEXT NOT NULL CHECK (state IN ('bound','ok','drift','dead')),
  acquired_at TEXT NOT NULL, confirmed_at TEXT, burned_at TEXT);
CREATE TABLE IF NOT EXISTS outbox (
  id INTEGER PRIMARY KEY, payload TEXT NOT NULL, rownum INTEGER,
  status TEXT NOT NULL DEFAULT 'queued', tries INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS hashes (
  target INTEGER NOT NULL, h TEXT NOT NULL, PRIMARY KEY (target, h));
CREATE TABLE IF NOT EXISTS seen (
  h TEXT PRIMARY KEY, sig TEXT NOT NULL, open5 TEXT NOT NULL,
  nr INTEGER NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS quarantine (
  target INTEGER PRIMARY KEY, until TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reviews (
  id INTEGER PRIMARY KEY, nr INTEGER NOT NULL, done_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS posts (
  id INTEGER PRIMARY KEY, nr INTEGER NOT NULL, h TEXT NOT NULL,
  url TEXT, at TEXT NOT NULL, check_at TEXT NOT NULL, checked_at TEXT,
  state TEXT NOT NULL DEFAULT 'posted'
  CHECK (state IN ('posted','visible','deleted','gone')));
CREATE TABLE IF NOT EXISTS targets_state (
  nr INTEGER PRIMARY KEY, cap INTEGER NOT NULL DEFAULT 10,
  done_count INTEGER NOT NULL DEFAULT 0,
  posted_count INTEGER NOT NULL DEFAULT 0,
  last_done_at TEXT, next_due_at TEXT NOT NULL,
  week_start TEXT, done_week INTEGER DEFAULT 0,
  state TEXT NOT NULL DEFAULT 'active'
  CHECK (state IN ('active','done','quarantined')));
CREATE TABLE IF NOT EXISTS target_history (
  id INTEGER PRIMARY KEY, nr INTEGER NOT NULL, seq INTEGER NOT NULL,
  identity_id TEXT NOT NULL, market TEXT NOT NULL, asn TEXT NOT NULL,
  device_id TEXT NOT NULL, name TEXT NOT NULL, email_domain TEXT NOT NULL,
  at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS ix_outbox_status ON outbox(status);
CREATE INDEX IF NOT EXISTS ix_state_due ON targets_state(state, next_due_at);
CREATE INDEX IF NOT EXISTS ix_reviews_done ON reviews(done_at);
CREATE INDEX IF NOT EXISTS ix_posts_check ON posts(state, check_at);
"""

_conn = None


class Stale(Exception):
    pass


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _add_col(c, table, col, decl):
    cols = [r["name"] for r in c.execute("PRAGMA table_info(" + table + ")")]
    if cols and col not in cols:
        c.execute("ALTER TABLE " + table + " ADD COLUMN " + col + " " + decl)
        c.commit()
        print("migracja:", table, "+", col)


def _migrate(c):
    cols = [r["name"] for r in c.execute("PRAGMA table_info(reviews)")]
    if cols and "id" not in cols:
        c.execute("ALTER TABLE reviews RENAME TO reviews_old")
        c.execute("CREATE TABLE reviews (id INTEGER PRIMARY KEY,"
                  " nr INTEGER NOT NULL, done_at TEXT NOT NULL)")
        c.execute("INSERT INTO reviews(nr, done_at) SELECT nr, done_at FROM reviews_old")
        c.execute("DROP TABLE reviews_old")
        c.commit()
        print("migracja: reviews -> id")
    _add_col(c, "identities", "email_domain", "TEXT")
    _add_col(c, "identities", "canvas_seed", "INTEGER")
    _add_col(c, "leases", "country_actual", "TEXT")
    _add_col(c, "outbox", "rownum", "INTEGER")
    _add_col(c, "targets_state", "last_done_at", "TEXT")
    _add_col(c, "targets_state", "cap", "INTEGER DEFAULT 10")
    _add_col(c, "targets_state", "posted_count", "INTEGER DEFAULT 0")
    _add_col(c, "targets_state", "week_start", "TEXT")
    _add_col(c, "targets_state", "done_week", "INTEGER DEFAULT 0")


def conn():
    global _conn
    if _conn is None:
        os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
        _conn = sqlite3.connect(DB_PATH, timeout=30)
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.execute("PRAGMA busy_timeout=30000")
        _conn.execute("PRAGMA synchronous=NORMAL")
        _conn.executescript(SCHEMA)
        _migrate(_conn)
        _conn.commit()
    return _conn


def ip_seen(ip):
    return conn().execute("SELECT 1 FROM leases WHERE ip=?", (ip,)).fetchone() is not None


def canvas_seen(h):
    return conn().execute("SELECT 1 FROM identities WHERE canvas_hash=?",
                          (h,)).fetchone() is not None


def bind(ip, cc, asn, identity_id, country_actual=None):
    conn().execute(
        "INSERT INTO leases(ip,country,asn,identity_id,country_actual,state,acquired_at)"
        " VALUES(?,?,?,?,?,'bound',?)",
        (ip, cc, asn, identity_id, country_actual or cc, now()))
    conn().commit()


def set_state(ip, state):
    conn().execute("UPDATE leases SET state=?, confirmed_at=? WHERE ip=?",
                   (state, now() if state == "ok" else None, ip))
    conn().commit()


def burn(ip):
    conn().execute("UPDATE leases SET state='dead', burned_at=? WHERE ip=?", (now(), ip))
    conn().commit()


def prune_leases(keep_days=90):
    cut = (datetime.now(timezone.utc) - timedelta(days=keep_days)).isoformat()
    conn().execute("DELETE FROM leases WHERE acquired_at<? AND state='dead'", (cut,))
    conn().commit()


def prune_outbox(keep_days=14):
    cut = (datetime.now(timezone.utc) - timedelta(days=keep_days)).isoformat()
    conn().execute("DELETE FROM outbox WHERE status='sent' AND substr(payload,"
                   " instr(payload,'\"data\": \"')+9, 10) < ?", (cut[:10],))
    conn().commit()


def last_asns(cc, window=3):
    rows = conn().execute(
        "SELECT asn FROM leases WHERE country=? ORDER BY acquired_at DESC LIMIT ?",
        (cc, window)).fetchall()
    return [r["asn"] for r in rows]


def save_identity(i):
    conn().execute(
        "INSERT INTO identities(id,target_nr,cc,device_id,seed,canvas_hash,canvas_seed,"
        "ip,email,email_domain,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
        (i["id"], i["target_nr"], i["cc"], i["device"]["id"], i["seed"],
         i.get("canvas_hash"), i.get("canvas_seed"), i.get("ip"), i.get("email"),
         i.get("email_domain"), now()))
    conn().commit()


def all_hashes():
    return {r["h"] for r in conn().execute("SELECT h FROM seen")}


def seen():
    return {r["h"]: json.loads(r["sig"] or "[]")
            for r in conn().execute("SELECT h, sig FROM seen")}


def mark_seen(h, sig, open5, nr):
    conn().execute(
        "INSERT OR IGNORE INTO seen(h,sig,open5,nr,at) VALUES(?,?,?,?,?)",
        (h, json.dumps(sig), open5, nr, now()))
    conn().commit()


def mark_hash(target, h):
    conn().execute("INSERT OR IGNORE INTO hashes(target,h) VALUES(?,?)", (target, h))
    conn().commit()


def drop_hash(target, h):
    conn().execute("DELETE FROM hashes WHERE target=? AND h=?", (target, h))
    conn().commit()


def used_hashes(target):
    return {r["h"] for r in conn().execute("SELECT h FROM hashes WHERE target=?",
                                           (target,))}


def done_today():
    start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return conn().execute("SELECT COUNT(*) c FROM reviews WHERE done_at>=?",
                          (start.isoformat(),)).fetchone()["c"]


def posted_today():
    start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return conn().execute("SELECT COUNT(*) c FROM posts WHERE at>=?",
                          (start.isoformat(),)).fetchone()["c"]


def provider_today(kind):
    d = datetime.now().strftime("%Y-%m-%d")
    return conn().execute(
        "SELECT COUNT(*) c FROM outbox WHERE payload LIKE ? AND payload LIKE ?",
        ('%"data": "' + d + '"%', '%"provider": "' + kind + '"%')).fetchone()["c"]


def mark_done(nr):
    conn().execute("INSERT INTO reviews(nr,done_at) VALUES(?,?)", (nr, now()))
    conn().commit()


def quarantine(nr, hours=48):
    until = (datetime.now(timezone.utc) + timedelta(hours=hours)).isoformat()
    conn().execute("INSERT OR REPLACE INTO quarantine(target,until) VALUES(?,?)",
                   (nr, until))
    conn().execute("UPDATE targets_state SET state='quarantined' WHERE nr=?", (nr,))
    conn().commit()


def seed(targets):
    for t in targets:
        offset = 0 if t.get("core") else random.randint(0, 30)
        conn().execute(
            "INSERT OR IGNORE INTO targets_state(nr,cap,next_due_at) VALUES(?,?,?)",
            (t["nr"], t.get("cap", 10),
             (datetime.now(timezone.utc) + timedelta(days=offset)).isoformat()))
        conn().execute("UPDATE targets_state SET cap=? WHERE nr=?",
                       (t.get("cap", 10), t["nr"]))
    conn().commit()


def _week_key():
    d = datetime.now(timezone.utc).isocalendar()
    return str(d[0]) + "-" + str(d[1])


def due_nrs(limit=500):
    c = conn()
    tydz = _week_key()
    c.execute("UPDATE targets_state SET week_start=?, done_week=0,"
              " state=CASE WHEN state='done' THEN 'active' ELSE state END"
              " WHERE week_start IS NULL OR week_start<>?", (tydz, tydz))
    c.commit()
    rows = c.execute("SELECT nr FROM targets_state WHERE state='active'"
                     " AND next_due_at<=? ORDER BY next_due_at LIMIT ?",
                     (now(), limit)).fetchall()
    return {r["nr"] for r in rows}


def bump_week(nr, quota):
    row = conn().execute("SELECT done_week FROM targets_state WHERE nr=?",
                         (nr,)).fetchone()
    n = (row["done_week"] if row and row["done_week"] is not None else 0) + 1
    if n >= quota:
        conn().execute("UPDATE targets_state SET done_week=?, last_done_at=?,"
                       " next_due_at=?, state='done' WHERE nr=?",
                       (n, now(), now(), nr))
    else:
        godz = (7 * 24 / max(quota, 1)) * random.uniform(0.6, 1.4)
        nxt = (datetime.now(timezone.utc) + timedelta(hours=godz)).isoformat()
        conn().execute("UPDATE targets_state SET done_week=?, last_done_at=?,"
                       " next_due_at=? WHERE nr=?", (n, now(), nxt, nr))
    conn().commit()


def due_targets(targets, limit=5):
    c = conn()
    c.execute("UPDATE targets_state SET state='active' WHERE state='quarantined'"
              " AND nr IN (SELECT target FROM quarantine WHERE until<=?)", (now(),))
    c.commit()
    rows = c.execute(
        "SELECT nr FROM targets_state WHERE state='active' AND next_due_at<=?"
        " ORDER BY next_due_at LIMIT ?", (now(), limit)).fetchall()
    due = {r["nr"] for r in rows}
    return [t for t in targets if t["nr"] in due]


def schedule_next(nr, cap):
    row = conn().execute("SELECT done_count FROM targets_state WHERE nr=?",
                         (nr,)).fetchone()
    n = (row["done_count"] if row else 0) + 1
    if n >= cap:
        conn().execute("UPDATE targets_state SET done_count=?, state='done' WHERE nr=?",
                       (n, nr))
    else:
        days = 5 + n * 2 + random.uniform(0, 5)
        nxt = (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()
        conn().execute(
            "UPDATE targets_state SET done_count=?, last_done_at=?, next_due_at=?"
            " WHERE nr=?", (n, now(), nxt, nr))
    conn().commit()


def note_posted(nr, body, url):
    """Tekst zajęty na zawsze, cooldown ustawiony, wpis do sprawdzenia."""
    mark_hash(nr, body["h"])
    mark_seen(body["h"], body.get("sig") or [], body.get("open5") or "", nr)
    row = conn().execute("SELECT posted_count FROM targets_state WHERE nr=?",
                         (nr,)).fetchone()
    n = (row["posted_count"] if row else 0) + 1
    days = 0.85 + random.uniform(0, 0.3)
    nxt = (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()
    conn().execute(
        "UPDATE targets_state SET posted_count=?, last_done_at=?, next_due_at=?"
        " WHERE nr=?", (n, now(), nxt, nr))
    check = (datetime.now(timezone.utc)
             + timedelta(minutes=30)).isoformat(timespec="seconds")
    cur = conn().execute(
        "INSERT INTO posts(nr,h,url,at,check_at) VALUES(?,?,?,?,?)",
        (nr, body["h"], url, now(), check))
    conn().commit()
    return cur.lastrowid


def mark_visible(nr, post_id):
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


def mark_deleted(nr, h, post_id):
    drop_hash(nr, h)
    row = conn().execute("SELECT posted_count FROM targets_state WHERE nr=?",
                         (nr,)).fetchone()
    if row:
        conn().execute("UPDATE targets_state SET posted_count=? WHERE nr=?",
                       (max(row["posted_count"] - 1, 0), nr))
    conn().execute("UPDATE targets_state SET state='active' WHERE nr=?"
                   " AND state='done' AND done_count < cap", (nr,))
    conn().execute("UPDATE posts SET state='deleted', checked_at=? WHERE id=?",
                   (now(), post_id))
    conn().commit()


def pending_checks(limit=20):
    return conn().execute(
        "SELECT * FROM posts WHERE state='posted' AND check_at<=?"
        " ORDER BY check_at LIMIT ?", (now(), limit)).fetchall()


def set_check_state(post_id, state):
    conn().execute("UPDATE posts SET state=?, checked_at=? WHERE id=?",
                   (state, now(), post_id))
    conn().commit()


def last_identities(nr, n=5):
    return conn().execute(
        "SELECT * FROM target_history WHERE nr=? ORDER BY seq DESC LIMIT ?",
        (nr, n)).fetchall()


def record_identity(nr, ident, lease, market_key):
    seq = conn().execute(
        "SELECT COALESCE(MAX(seq),0)+1 s FROM target_history WHERE nr=?",
        (nr,)).fetchone()["s"]
    conn().execute(
        "INSERT INTO target_history(nr,seq,identity_id,market,asn,device_id,name,"
        "email_domain,at) VALUES(?,?,?,?,?,?,?,?,?)",
        (nr, seq, ident["id"], market_key, lease.asn, ident["device"]["id"],
         ident["name"], ident["email_domain"], now()))
    conn().commit()


def name_last_used(name):
    r = conn().execute("SELECT MAX(at) a FROM target_history WHERE name=?",
                       (name,)).fetchone()
    return r["a"] if r and r["a"] else ""


def name_free(name, days):
    """False, jeśli imię i nazwisko było użyte w ostatnich `days` dniach."""
    if days <= 0:
        return True
    last = name_last_used(name)
    if not last:
        return True
    cut = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    return last < cut


def names_on_target(nr, days=0):
    if days > 0:
        cut = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        rows = conn().execute(
            "SELECT name FROM target_history WHERE nr=? AND at>=?", (nr, cut))
    else:
        rows = conn().execute("SELECT name FROM target_history WHERE nr=?", (nr,))
    return {r["name"] for r in rows}


def device_usage():
    """id urządzenia -> (liczba użyć, ostatnie użycie)."""
    out = {}
    for r in conn().execute(
            "SELECT device_id, COUNT(*) c, MAX(created_at) last FROM identities"
            " GROUP BY device_id"):
        out[r["device_id"]] = (r["c"], r["last"] or "")
    return out


def fp_seen(device_id, canvas_seed):
    return conn().execute(
        "SELECT 1 FROM identities WHERE device_id=? AND canvas_seed=?",
        (device_id, canvas_seed)).fetchone() is not None


def assert_fresh(nr, ident, lease, window=5):
    pula = ident.get("mail_kind") == "pool"
    for r in last_identities(nr, window):
        if r["asn"] == lease.asn:
            raise Stale("asn " + lease.asn)
        if r["device_id"] == ident["device"]["id"]:
            raise Stale("device " + ident["device"]["id"])
        if r["name"] == ident["name"]:
            raise Stale("name")
        if not pula and r["email_domain"] == ident["email_domain"]:
            raise Stale("mail " + ident["email_domain"])
