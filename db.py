import contextlib, json, os, random, sqlite3, threading
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import config
from config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS identities (
  id TEXT PRIMARY KEY, target_nr INTEGER, cc TEXT, device_id TEXT,
  seed TEXT, canvas_seed INTEGER, canvas_hash TEXT, ip TEXT, email TEXT,
  email_domain TEXT, viewport TEXT, ready_at TEXT,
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
  id INTEGER PRIMARY KEY, nr INTEGER NOT NULL, h TEXT NOT NULL, stars INTEGER,
  url TEXT, at TEXT NOT NULL, check_at TEXT NOT NULL, checked_at TEXT,
  state TEXT NOT NULL DEFAULT 'posted'
  CHECK (state IN ('posted','visible','deleted','gone')));
CREATE TABLE IF NOT EXISTS targets_state (
  nr INTEGER PRIMARY KEY, cap INTEGER NOT NULL DEFAULT 10,
  done_count INTEGER NOT NULL DEFAULT 0,
  posted_count INTEGER NOT NULL DEFAULT 0, hour_pref INTEGER,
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

SCHEMA2 = """
CREATE TABLE IF NOT EXISTS verify_queue (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  identity_id TEXT NOT NULL, post_id INTEGER, mail TEXT NOT NULL,
  url TEXT, created_at TEXT NOT NULL, due_at TEXT NOT NULL,
  tries INTEGER DEFAULT 0, state TEXT DEFAULT 'wait', note TEXT DEFAULT '');
CREATE INDEX IF NOT EXISTS ix_verify_due ON verify_queue(state, due_at);
CREATE TABLE IF NOT EXISTS mail_store (
  email TEXT PRIMARY KEY, provider TEXT NOT NULL, password TEXT,
  oauth INTEGER DEFAULT 0, host TEXT, account_id TEXT,
  until TEXT, created_at TEXT NOT NULL, dead_at TEXT);
CREATE TABLE IF NOT EXISTS gb_usage (day TEXT PRIMARY KEY, mb REAL DEFAULT 0);
CREATE TABLE IF NOT EXISTS alerts (tag TEXT PRIMARY KEY, msg TEXT, at TEXT, active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS mail_use (
  email TEXT NOT NULL, day TEXT NOT NULL, n INTEGER DEFAULT 0,
  PRIMARY KEY (email, day));
"""

_conn = None
_LOCK = threading.RLock()


@contextlib.contextmanager
def tx():
    """Transakcja pod blokada procesu. Uzywana w krytycznych zapisach."""
    with _LOCK:
        c = conn()
        try:
            c.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError:
            pass
        try:
            yield c
            c.commit()
        except Exception:
            c.rollback()
            raise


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
    _add_col(c, "identities", "viewport", "TEXT")
    _add_col(c, "identities", "ready_at", "TEXT")
    _add_col(c, "identities", "warm_sessions", "INTEGER DEFAULT 0")
    _add_col(c, "identities", "warm_last_at", "TEXT")
    _add_col(c, "identities", "verify_state", "TEXT DEFAULT ''")
    _add_col(c, "identities", "verify_at", "TEXT")
    _add_col(c, "identities", "mail_id", "TEXT")
    _add_col(c, "identities", "mail_pw", "TEXT")
    _add_col(c, "identities", "prep_count", "INTEGER DEFAULT 0")
    _add_col(c, "identities", "prep_at", "TEXT")
    _add_col(c, "identities", "prep_tries", "INTEGER DEFAULT 0")
    _add_col(c, "posts", "kind", "TEXT DEFAULT 'main'")
    _add_col(c, "identities", "prep_count", "INTEGER DEFAULT 0")
    _add_col(c, "identities", "prep_at", "TEXT")
    _add_col(c, "identities", "prep_tries", "INTEGER DEFAULT 0")
    _add_col(c, "posts", "kind", "TEXT DEFAULT 'main'")
    _add_col(c, "outbox", "created_at", "TEXT")
    _add_col(c, "outbox", "key", "TEXT")
    _add_col(c, "posts", "confirmed_at", "TEXT")
    _add_col(c, "posts", "identity_id", "TEXT")
    _add_col(c, "seen", "tri", "TEXT")
    _add_col(c, "seen", "burnt", "INTEGER DEFAULT 0")
    _add_col(c, "targets_state", "first_seen", "TEXT")
    c.execute("CREATE UNIQUE INDEX IF NOT EXISTS ix_outbox_key ON outbox(key)")
    c.execute("CREATE INDEX IF NOT EXISTS ix_posts_recheck ON posts(state, check_at)")
    _add_col(c, "leases", "country_actual", "TEXT")
    _add_col(c, "outbox", "rownum", "INTEGER")
    _add_col(c, "posts", "stars", "INTEGER")
    _add_col(c, "targets_state", "last_done_at", "TEXT")
    _add_col(c, "targets_state", "cap", "INTEGER DEFAULT 10")
    _add_col(c, "targets_state", "posted_count", "INTEGER DEFAULT 0")
    _add_col(c, "targets_state", "week_start", "TEXT")
    _add_col(c, "targets_state", "done_week", "INTEGER DEFAULT 0")
    _add_col(c, "targets_state", "hour_pref", "INTEGER")
    _add_col(c, "mail_store", "user", "TEXT")
    c.execute("CREATE INDEX IF NOT EXISTS ix_ident_warm"
              " ON identities(state, cc, ready_at)")
    c.commit()


def conn():
    global _conn
    if _conn is None:
        os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
        _conn = sqlite3.connect(DB_PATH, timeout=30, check_same_thread=False)
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.execute("PRAGMA busy_timeout=30000")
        _conn.execute("PRAGMA synchronous=NORMAL")
        _conn.executescript(SCHEMA)
        _conn.executescript(SCHEMA2)
        _migrate(_conn)
        _conn.commit()
    return _conn


def ip_seen(ip):
    return conn().execute("SELECT 1 FROM leases WHERE ip=?", (ip,)).fetchone() is not None


def canvas_seen(h, skip=None):
    if skip:
        return conn().execute(
            "SELECT 1 FROM identities WHERE canvas_hash=? AND id<>?",
            (h, skip)).fetchone() is not None
    return conn().execute("SELECT 1 FROM identities WHERE canvas_hash=?",
                          (h,)).fetchone() is not None


def bind(ip, cc, asn, identity_id, country_actual=None):
    # tozsamosc moze wrocic (weryfikacja, kontrola) - zwalniamy stary slot,
    # zostawiajac wiersz, zeby stary IP nie wrocil do obiegu
    conn().execute("UPDATE leases SET identity_id=NULL WHERE identity_id=?",
                   (identity_id,))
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
    conn().execute("DELETE FROM outbox WHERE status='sent'"
                   " AND COALESCE(created_at,'') < ?", (cut[:10],))
    conn().commit()

def last_asns(cc, window=3):
    rows = conn().execute(
        "SELECT asn FROM leases WHERE country=? ORDER BY acquired_at DESC LIMIT ?",
        (cc, window)).fetchall()
    return [r["asn"] for r in rows]


def save_identity(i, state="new", ready_at=None):
    vp = i.get("viewport") or (0, 0)
    conn().execute(
        "INSERT INTO identities(id,target_nr,cc,device_id,seed,canvas_hash,"
        "canvas_seed,viewport,ip,email,email_domain,state,ready_at,created_at)"
        " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (i["id"], i["target_nr"], i["cc"], i["device"]["id"], i["seed"],
         i.get("canvas_hash"), i.get("canvas_seed"),
         str(vp[0]) + "x" + str(vp[1]), i.get("ip"), i.get("email"),
         i.get("email_domain"), state, ready_at, now()))
    conn().commit()


def warm_pending(cc):
    return conn().execute(
        "SELECT COUNT(*) c FROM identities WHERE state='warm' AND cc=?",
        (cc,)).fetchone()["c"]


def warm_ready(cc):
    return conn().execute(
        "SELECT * FROM identities WHERE state='warm' AND cc=? AND ready_at<=?"
        " AND COALESCE(warm_sessions,0)>=?"
        " ORDER BY ready_at LIMIT 1",
        (cc, now(), config.WARM_BROWSE_MIN)).fetchone()


def warm_age_days(ident_id):
    r = conn().execute("SELECT created_at FROM identities WHERE id=?",
                       (ident_id,)).fetchone()
    if not r:
        return 0.0
    try:
        t = datetime.fromisoformat(r["created_at"])
    except Exception:
        return 0.0
    return (datetime.now(timezone.utc) - t).total_seconds() / 86400


def warm_drop(ident_id, state="dead"):
    conn().execute("UPDATE identities SET state=? WHERE id=?", (state, ident_id))
    conn().commit()


def prep_ready(limit=1):
    """Konta po rejestracji, ktore czekaja na opinie przygotowawcza."""
    return conn().execute(
        "SELECT * FROM identities WHERE state='warm' AND ready_at<=?"
        " AND COALESCE(prep_count,0)=0 ORDER BY ready_at LIMIT ?",
        (now(), limit)).fetchall()


def prep_pending(cc):
    return conn().execute(
        "SELECT COUNT(*) c FROM identities WHERE state='warm' AND cc=?"
        " AND COALESCE(prep_count,0)=0", (cc,)).fetchone()["c"]


def prep_done(ident_id, godz):
    ready = (datetime.now(timezone.utc) + timedelta(hours=godz)).isoformat()
    conn().execute("UPDATE identities SET state='prepped',"
                   " prep_count=COALESCE(prep_count,0)+1, prep_at=?, ready_at=?,"
                   " prep_tries=0 WHERE id=?", (now(), ready, ident_id))
    conn().commit()


def prep_delay(ident_id, godz):
    ready = (datetime.now(timezone.utc) + timedelta(hours=godz)).isoformat()
    conn().execute("UPDATE identities SET ready_at=?,"
                   " prep_tries=COALESCE(prep_tries,0)+1 WHERE id=?",
                   (ready, ident_id))
    conn().commit()


def prepped_ready(cc):
    return conn().execute(
        "SELECT * FROM identities WHERE state='prepped' AND cc=? AND ready_at<=?"
        " ORDER BY ready_at LIMIT 1", (cc, now())).fetchone()


def note_prep(ident, domena, body, url):
    cur = conn().execute(
        "INSERT INTO posts(nr,h,stars,url,at,check_at,identity_id,kind)"
        " VALUES(0,?,?,?,?,?,?,'prep')",
        (body.get("h") or "", body.get("stars"), url, now(), now(),
         ident["id"]))
    conn().commit()
    return cur.lastrowid


def prep_ready(limit=1):
    """Konta po rejestracji, ktore czekaja na opinie przygotowawcza."""
    return conn().execute(
        "SELECT * FROM identities WHERE state='warm' AND ready_at<=?"
        " AND COALESCE(prep_count,0)=0 ORDER BY ready_at LIMIT ?",
        (now(), limit)).fetchall()


def prep_pending(cc):
    return conn().execute(
        "SELECT COUNT(*) c FROM identities WHERE state='warm' AND cc=?"
        " AND COALESCE(prep_count,0)=0", (cc,)).fetchone()["c"]


def prep_done(ident_id, godz):
    ready = (datetime.now(timezone.utc) + timedelta(hours=godz)).isoformat()
    conn().execute("UPDATE identities SET state='prepped',"
                   " prep_count=COALESCE(prep_count,0)+1, prep_at=?, ready_at=?,"
                   " prep_tries=0 WHERE id=?", (now(), ready, ident_id))
    conn().commit()


def prep_delay(ident_id, godz):
    ready = (datetime.now(timezone.utc) + timedelta(hours=godz)).isoformat()
    conn().execute("UPDATE identities SET ready_at=?,"
                   " prep_tries=COALESCE(prep_tries,0)+1 WHERE id=?",
                   (ready, ident_id))
    conn().commit()


def prepped_ready(cc):
    return conn().execute(
        "SELECT * FROM identities WHERE state='prepped' AND cc=? AND ready_at<=?"
        " ORDER BY ready_at LIMIT 1", (cc, now())).fetchone()


def note_prep(ident, domena, body, url):
    cur = conn().execute(
        "INSERT INTO posts(nr,h,stars,url,at,check_at,identity_id,kind)"
        " VALUES(0,?,?,?,?,?,?,'prep')",
        (body.get("h") or "", body.get("stars"), url, now(), now(),
         ident["id"]))
    conn().commit()
    return cur.lastrowid


def prune_warm(keep_days=10):
    cut = (datetime.now(timezone.utc) - timedelta(days=keep_days)).isoformat()
    rows = conn().execute(
        "SELECT id FROM identities WHERE state='warm' AND created_at<?",
        (cut,)).fetchall()
    ids = [r["id"] for r in rows]
    for i in ids:
        conn().execute("UPDATE identities SET state='dead' WHERE id=?", (i,))
    conn().commit()
    return ids


def all_hashes():
    return {r["h"] for r in conn().execute("SELECT h FROM seen")}


def _lista(v):
    if not v:
        return []
    try:
        x = json.loads(v)
        for _ in range(3):
            if not isinstance(x, str):
                break
            x = json.loads(x)
        return x if isinstance(x, list) else []
    except Exception:
        return []


def seen():
    out = {}
    for r in conn().execute("SELECT h, sig, open5, tri, nr, burnt FROM seen"):
        try:
            out[r["h"]] = {"sig": _lista(r["sig"]),
                           "tri": _lista(r["tri"]),
                           "open5": r["open5"], "nr": r["nr"],
                           "burnt": r["burnt"] or 0}
        except Exception:
            out[r["h"]] = {"sig": [], "tri": [], "open5": r["open5"],
                           "nr": r["nr"], "burnt": r["burnt"] or 0}
    return out


def mark_seen(h, sig, open5, nr, tri=None):
    conn().execute(
        "INSERT OR IGNORE INTO seen(h,sig,open5,tri,nr,at) VALUES(?,?,?,?,?,?)",
        (h, json.dumps(sig), open5, json.dumps(tri or []), nr, now()))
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


def recent_stars(nr, days=7):
    cut = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    return [r["stars"] for r in conn().execute(
        "SELECT stars FROM posts WHERE nr=? AND at>=? AND state<>'deleted'",
        (nr, cut)) if r["stars"]]


def done_today():
    start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return conn().execute("SELECT COUNT(*) c FROM reviews WHERE done_at>=?",
                          (start.isoformat(),)).fetchone()["c"]


def posted_today():
    start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return conn().execute("SELECT COUNT(*) c FROM posts WHERE at>=?"
                          " AND COALESCE(kind,'main')='main'",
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
    lo, hi = config.QUIET
    for t in targets:
        offset = 0 if t.get("core") else random.randint(0, 3)
        conn().execute(
            "INSERT OR IGNORE INTO targets_state(nr,cap,next_due_at,hour_pref,first_seen)"
            " VALUES(?,?,?,?,?)",
            (t["nr"], t.get("cap", 10),
             (datetime.now(timezone.utc) + timedelta(days=offset)).isoformat(),
             random.randint(lo, max(lo, hi - 1)), now()))
        conn().execute("UPDATE targets_state SET cap=?, hour_pref=COALESCE(hour_pref,?)"
                       " WHERE nr=?", (t.get("cap", 10), random.randint(lo, max(lo, hi - 1)),
                                       t["nr"]))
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
    tydz = _week_key()
    c.execute("UPDATE targets_state SET week_start=?, done_week=0,"
              " state=CASE WHEN state='done' THEN 'active' ELSE state END"
              " WHERE week_start IS NULL OR week_start<>?", (tydz, tydz))
    c.commit()
    ramp = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
    ramp2 = (datetime.now(timezone.utc) - timedelta(days=14)).isoformat()
    gap = (datetime.now(timezone.utc)
           - timedelta(hours=config.MIN_GAP_H[0])).isoformat()
    rows = c.execute(
        "SELECT nr, hour_pref FROM targets_state WHERE state='active'"
        " AND next_due_at<=? AND COALESCE(done_week,0) <"
        "   (CASE WHEN COALESCE(first_seen,'') > ? THEN ?"
        "         WHEN COALESCE(first_seen,'') > ? THEN ?"
        "         ELSE ? END)"
        " AND (last_done_at IS NULL OR last_done_at <= ?)"
        " ORDER BY next_due_at LIMIT ?",
        (now(), ramp, config.RAMP_WEEK1, ramp2, config.RAMP_WEEK2,
         config.PER_WEEK, gap, limit * 4)).fetchall()
    by_nr = {t["nr"]: t for t in targets}
    blisko = []
    for r in rows:
        t = by_nr.get(r["nr"])
        if not t:
            continue
        pref = r["hour_pref"]
        if pref is None:
            continue
        h = datetime.now(ZoneInfo(t["market"]["tz"])).hour
        if abs(h - pref) <= config.HOUR_SPREAD:
            blisko.append(t)
    if not blisko:
        blisko = [by_nr[r["nr"]] for r in rows if r["nr"] in by_nr]
    return blisko[:limit]


def schedule_next(nr, cap):
    row = conn().execute("SELECT done_count FROM targets_state WHERE nr=?",
                         (nr,)).fetchone()
    n = (row["done_count"] if row else 0) + 1
    if n >= cap:
        conn().execute("UPDATE targets_state SET done_count=?, state='done' WHERE nr=?",
                       (n, nr))
    else:
        godz = random.uniform(*config.MIN_GAP_H)
        nxt = (datetime.now(timezone.utc) + timedelta(hours=godz)).isoformat()
        conn().execute(
            "UPDATE targets_state SET done_count=?, last_done_at=?, next_due_at=?"
            " WHERE nr=?", (n, now(), nxt, nr))
    conn().commit()


def note_posted(nr, body, url, identity_id=None):
    """Tekst zajęty na zawsze, cooldown ustawiony, wpis do sprawdzenia."""
    mark_hash(nr, body["h"])
    mark_seen(body["h"], body.get("sig") or [], body.get("open5") or "", nr,
              body.get("tri") or [])
    row = conn().execute("SELECT posted_count FROM targets_state WHERE nr=?",
                         (nr,)).fetchone()
    n = (row["posted_count"] if row else 0) + 1
    nxt = (datetime.now(timezone.utc)
           + timedelta(hours=random.uniform(*config.MIN_GAP_H))).isoformat()
    conn().execute(
        "UPDATE targets_state SET posted_count=?, last_done_at=?, next_due_at=?,"
        " done_week=COALESCE(done_week,0)+1 WHERE nr=?",
        (n, now(), nxt, nr))
    check = (datetime.now(timezone.utc)
             + timedelta(minutes=30)).isoformat(timespec="seconds")
    cur = conn().execute(
        "INSERT INTO posts(nr,h,stars,url,at,check_at,identity_id)"
        " VALUES(?,?,?,?,?,?,?)",
        (nr, body["h"], body.get("stars"), url, now(), check, identity_id))
    conn().commit()
    return cur.lastrowid


def mark_visible(nr, post_id):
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
    conn().execute("UPDATE posts SET state='visible', confirmed_at=?, checked_at=?"
                   " WHERE id=?", (now(), now(), post_id))
    conn().execute("INSERT INTO reviews(nr,done_at) VALUES(?,?)", (nr, now()))
    conn().commit()
    t = conn().execute("SELECT cap FROM targets_state WHERE nr=?", (nr,)).fetchone()
    schedule_next(nr, t["cap"] if t else 1)


def mark_deleted(nr, h, post_id):
    drop_hash(nr, h)
    conn().execute("UPDATE seen SET burnt=1 WHERE h=?", (h,))
    row = conn().execute("SELECT posted_count FROM targets_state WHERE nr=?",
                         (nr,)).fetchone()
    if row:
        conn().execute("UPDATE targets_state SET posted_count=? WHERE nr=?",
                       (max(row["posted_count"] - 1, 0), nr))
    conf = conn().execute("SELECT confirmed_at FROM posts WHERE id=?",
                          (post_id,)).fetchone()
    if conf and conf["confirmed_at"]:
        conn().execute("UPDATE targets_state SET done_count=MAX(done_count-1,0)"
                       " WHERE nr=?", (nr,))
    conn().execute("UPDATE targets_state SET state='active' WHERE nr=?"
                   " AND state='done' AND done_count < cap", (nr,))
    conn().execute("UPDATE posts SET state='deleted', checked_at=? WHERE id=?",
                   (now(), post_id))
    conn().commit()


def pending_checks(limit=20):
    return conn().execute(
        "SELECT * FROM posts WHERE state IN ('posted','visible') AND check_at<=?"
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
    moj = str(ident.get("email") or "").lower()
    # gmail: unikalnosc po pelnym adresie, nie po domenie (wszystkie sa gmail.com)
    pula = ident.get("mail_kind") == "pool" or moj.endswith("@gmail.com")
    for w in conn().execute(
            "SELECT device_id, email, email_domain FROM identities"
            " WHERE target_nr=? AND state IN ('warm','prepped','used')", (nr,)):
        if w["device_id"] == ident["device"]["id"]:
            raise Stale("warm device " + ident["device"]["id"])
        if w["email"] and str(w["email"]).lower() == moj:
            raise Stale("warm mail " + moj)
        if not pula and w["email_domain"] == ident.get("email_domain"):
            raise Stale("warm mail " + str(ident.get("email_domain")))
    for r in last_identities(nr, window):
        if r["asn"] == lease.asn:
            raise Stale("asn " + lease.asn)
        if r["device_id"] == ident["device"]["id"]:
            raise Stale("device " + ident["device"]["id"])
        if r["name"] == ident["name"]:
            raise Stale("name")
        if not pula and r["email_domain"] == ident["email_domain"]:
            raise Stale("mail " + ident["email_domain"])


def warm_browse_candidate(gap_h=6):
    cut = (datetime.now(timezone.utc) - timedelta(hours=gap_h)).isoformat()
    return conn().execute(
        "SELECT * FROM identities WHERE state='warm'"
        " AND COALESCE(warm_sessions,0)<?"
        " AND (warm_last_at IS NULL OR warm_last_at<=?)"
        " ORDER BY COALESCE(warm_last_at,'') LIMIT 1",
        (config.WARM_BROWSE_MIN, cut)).fetchone()


def warm_browsed(ident_id):
    conn().execute("UPDATE identities SET warm_sessions=COALESCE(warm_sessions,0)+1,"
                   " warm_last_at=? WHERE id=?", (now(), ident_id))
    conn().commit()


def verify_add(identity_id, post_id, mail, url):
    due = (datetime.now(timezone.utc)
           + timedelta(hours=random.uniform(*config.VERIFY_DELAY_H))).isoformat()
    conn().execute(
        "INSERT INTO verify_queue(identity_id,post_id,mail,url,created_at,due_at)"
        " VALUES(?,?,?,?,?,?)", (identity_id, post_id, mail, url, now(), due))
    conn().commit()


def verify_delay(vq_id, hours):
    due = (datetime.now(timezone.utc) + timedelta(hours=hours)).isoformat()
    conn().execute("UPDATE verify_queue SET due_at=? WHERE id=?", (due, vq_id))
    conn().commit()


def verify_due(limit=3):
    return conn().execute(
        "SELECT * FROM verify_queue WHERE state='wait' AND due_at<=?"
        " ORDER BY due_at LIMIT ?", (now(), limit)).fetchall()


def verify_set(vq_id, state, note=""):
    conn().execute("UPDATE verify_queue SET state=?, note=?, tries=tries+1"
                   " WHERE id=?", (state, note, vq_id))
    conn().commit()


def verify_wait(identity_id):
    return conn().execute("SELECT 1 FROM verify_queue WHERE identity_id=?"
                          " AND state='wait'", (identity_id,)).fetchone() is not None


def prune_used(keep_days=3):
    """Profile kont uzytych, bez oczekujacej weryfikacji."""
    cut = (datetime.now(timezone.utc) - timedelta(days=keep_days)).isoformat()
    rows = conn().execute(
        "SELECT id FROM identities WHERE state='used' AND created_at<?"
        " AND id NOT IN (SELECT identity_id FROM verify_queue WHERE state='wait')",
        (cut,)).fetchall()
    return [r["id"] for r in rows]


def pick_mail_cred(email):
    return conn().execute("SELECT * FROM mail_store WHERE email=? AND dead_at IS NULL",
                          (email,)).fetchone()


def save_mail_cred(email, provider, password=None, oauth=0, host=None,
                   account_id=None, user=None):
    until = (datetime.now(timezone.utc)
             + timedelta(days=config.MAIL_KEEPALIVE_DAYS)).isoformat()
    conn().execute(
        "INSERT INTO mail_store(email,provider,password,oauth,host,account_id,"
        "user,until,created_at) VALUES(?,?,?,?,?,?,?,?,?)"
        " ON CONFLICT(email) DO UPDATE SET provider=excluded.provider,"
        "password=COALESCE(excluded.password,password),"
        "oauth=COALESCE(excluded.oauth,oauth),host=COALESCE(excluded.host,host),"
        "account_id=COALESCE(excluded.account_id,account_id),"
        "user=COALESCE(excluded.user,user),"
        "until=excluded.until,dead_at=NULL",
        (email, provider, password, oauth, host, account_id, user, until, now()))
    conn().commit()


def gmail_use(email):
    """Licznik aliasow zrobionych z danego konta w dobie UTC."""
    d = datetime.now(timezone.utc).date().isoformat()
    conn().execute("INSERT INTO mail_use(email,day,n) VALUES(?,?,1)"
                   " ON CONFLICT(email,day) DO UPDATE SET n=n+1",
                   (str(email).lower(), d))
    conn().commit()


def gmail_today(email):
    d = datetime.now(timezone.utc).date().isoformat()
    r = conn().execute("SELECT n FROM mail_use WHERE email=? AND day=?",
                       (str(email).lower(), d)).fetchone()
    return r["n"] if r else 0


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


def alert_add(tag, msg):
    conn().execute("INSERT OR REPLACE INTO alerts(tag,msg,at,active)"
                   " VALUES(?,?,?,1)", (tag, msg, now()))
    conn().commit()


def alert_active(tag):
    return conn().execute("SELECT 1 FROM alerts WHERE tag=? AND active=1",
                          (tag,)).fetchone() is not None


def alert_resolve(tag):
    conn().execute("UPDATE alerts SET active=0 WHERE tag=?", (tag,))
    conn().commit()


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
