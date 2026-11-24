import sqlite3, os, random
from datetime import datetime, timedelta, timezone

from config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS identities (
  id TEXT PRIMARY KEY, target_nr INTEGER, cc TEXT, device_id TEXT,
  seed TEXT, canvas_hash TEXT, ip TEXT, email TEXT,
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
CREATE TABLE IF NOT EXISTS quarantine (
  target INTEGER PRIMARY KEY, until TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reviews (
  nr INTEGER PRIMARY KEY, done_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS targets_state (
  nr INTEGER PRIMARY KEY, done_count INTEGER NOT NULL DEFAULT 0,
  last_done_at TEXT, next_due_at TEXT NOT NULL,
  state TEXT NOT NULL DEFAULT 'active'
  CHECK (state IN ('active','done','quarantined')));
CREATE TABLE IF NOT EXISTS target_history (
  id INTEGER PRIMARY KEY, nr INTEGER NOT NULL, seq INTEGER NOT NULL,
  identity_id TEXT NOT NULL, market TEXT NOT NULL, asn TEXT NOT NULL,
  device_id TEXT NOT NULL, name TEXT NOT NULL, email_domain TEXT NOT NULL,
  at TEXT NOT NULL);
"""

_conn = None


class Stale(Exception):
    pass


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def conn():
    global _conn
    if _conn is None:
        os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
        _conn = sqlite3.connect(DB_PATH)
        _conn.row_factory = sqlite3.Row
        _conn.executescript(SCHEMA)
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


def last_asns(cc, window=3):
    rows = conn().execute(
        "SELECT asn FROM leases WHERE country=? ORDER BY acquired_at DESC LIMIT ?",
        (cc, window)).fetchall()
    return [r["asn"] for r in rows]


def save_identity(i):
    conn().execute(
        "INSERT INTO identities(id,target_nr,cc,device_id,seed,canvas_hash,ip,email,created_at)"
        " VALUES(?,?,?,?,?,?,?,?,?)",
        (i["id"], i["target_nr"], i["cc"], i["device"]["id"], i["seed"],
         i.get("canvas_hash"), i.get("ip"), i.get("email"), now()))
    conn().commit()


def used_hashes(target):
    return {r["h"] for r in conn().execute("SELECT h FROM hashes WHERE target=?",
                                           (target,))}


def mark_hash(target, h):
    conn().execute("INSERT OR IGNORE INTO hashes(target,h) VALUES(?,?)", (target, h))
    conn().commit()


def done_today():
    start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return conn().execute("SELECT COUNT(*) c FROM reviews WHERE done_at>=?",
                          (start.isoformat(),)).fetchone()["c"]


def mark_done(nr):
    conn().execute("INSERT OR REPLACE INTO reviews(nr,done_at) VALUES(?,?)", (nr, now()))
    conn().commit()


def quarantine(nr, hours=48):
    until = (datetime.now(timezone.utc) + timedelta(hours=hours)).isoformat()
    conn().execute("INSERT OR REPLACE INTO quarantine(target,until) VALUES(?,?)",
                   (nr, until))
    conn().execute("UPDATE targets_state SET state='quarantined' WHERE nr=?", (nr,))
    conn().commit()


def seed(targets):
    for t in targets:
        offset = 0 if t["core"] else random.randint(0, 30)
        conn().execute(
            "INSERT OR IGNORE INTO targets_state(nr,next_due_at) VALUES(?,?)",
            (t["nr"], (datetime.now(timezone.utc) +
                       timedelta(days=offset)).isoformat()))
    conn().commit()


def due_targets(targets, limit=5):
    rows = conn().execute(
        "SELECT nr FROM targets_state WHERE state='active' AND next_due_at<=?"
        " ORDER BY next_due_at LIMIT ?", (now(), limit)).fetchall()
    due = {r["nr"] for r in rows}
    q = {r["target"] for r in conn().execute(
        "SELECT target FROM quarantine WHERE until>?", (now(),))}
    return [t for t in targets if t["nr"] in due and t["nr"] not in q]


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


def last_identities(nr, n=2):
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
         ident["name"], ident["email"], now()))
    conn().commit()


def assert_fresh(nr, ident, lease, window=2):
    for r in last_identities(nr, window):
        if r["asn"] == lease.asn:
            raise Stale("asn " + lease.asn)
        if r["device_id"] == ident["device"]["id"]:
            raise Stale("device " + ident["device"]["id"])
        if r["name"] == ident["name"]:
            raise Stale("name")
        if r["email_domain"] == ident["email"]:
            raise Stale("mail")
