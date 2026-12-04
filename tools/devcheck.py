import db
import devices
import identity

t = 1
print("hist:", [dict(r) for r in db.last_identities(t, 4)])
print("zajete:", identity._zajete(t))
print("ids:", [d["id"] for d in devices.DEVICES])
for _ in range(3):
    i = identity.build(t, {"cc": "pl", "tz": "Europe/Warsaw",
                           "locale": "pl-PL", "lang": "pl"})
    print("dev:", i["device"]["id"])
