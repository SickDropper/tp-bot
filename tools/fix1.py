# -*- coding: utf-8 -*-
"""Domkniecie przebiegu, ktory wyszedl, ale wywalil sie na finish()."""
import json

import db, outbox

c = db.conn()

# podejscia 369 i 370 nie wyszly - usuwamy, zeby nie zaśmiecaly arkusza
c.execute("DELETE FROM outbox WHERE id IN (369, 370)")
c.commit()

# 371 to opinia, ktora realnie poszla
post = c.execute("SELECT * FROM posts WHERE id=2").fetchone()
outbox.finish(371, "done", review_url=(post["url"] if post else ""), post_id=2)

# tożsamość do historii, żeby ASN/urządzenie/imie działały w bramce
ident = c.execute("SELECT * FROM identities WHERE id='900c86f94a90bc0c'").fetchone()
p = json.loads(c.execute("SELECT payload FROM outbox WHERE id=371").fetchone()["payload"])
lease = c.execute("SELECT asn FROM leases WHERE ip=?", (ident["ip"],)).fetchone()


class L:
    asn = lease["asn"] if lease else ""


hist = c.execute("SELECT 1 FROM target_history WHERE identity_id=?",
                 (ident["id"],)).fetchone()
if not hist:
    db.record_identity(1, {"id": ident["id"],
                           "device": {"id": ident["device_id"]},
                           "name": p.get("imie", ""),
                           "email_domain": ident["email_domain"]},
                       L(), p.get("rynek", "PL"))
    print("dopisano tozsamosc do historii")

c.execute("UPDATE targets_state SET state='active' WHERE nr=1")
c.commit()

print("outbox:", [dict(r) for r in c.execute(
    "SELECT id, status, rownum FROM outbox ORDER BY id DESC LIMIT 3")])
print("hist target 1:", c.execute(
    "SELECT COUNT(*) c FROM target_history WHERE nr=1").fetchone()["c"])
print("seen:", len(db.seen()))
