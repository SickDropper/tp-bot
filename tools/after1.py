import db

c = db.conn()
print("seen:", len(db.seen()))
print("reviews:", c.execute("SELECT COUNT(*) FROM reviews").fetchone()[0])
print("posts:", [dict(r) for r in c.execute(
    "SELECT * FROM posts ORDER BY id DESC LIMIT 3")])
print("outbox:", [dict(r) for r in c.execute(
    "SELECT * FROM outbox ORDER BY id DESC LIMIT 3")])
print("target1:", dict(c.execute(
    "SELECT * FROM targets_state WHERE nr=1").fetchone() or {}))
print("ident:", [dict(r) for r in c.execute(
    "SELECT * FROM identities ORDER BY created_at DESC LIMIT 1")])
