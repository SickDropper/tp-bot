# -*- coding: utf-8 -*-
import base64, json, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
lokal = datetime.now(timezone.utc)
print("czas lokalny UTC:", lokal.isoformat())

try:
    req = urllib.request.Request("https://www.google.com", method="HEAD",
                                 headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        serwer = r.headers.get("Date")
    print("naglowek Date z google.com:", serwer)
    from email.utils import parsedate_to_datetime
    t = parsedate_to_datetime(serwer)
    delta = (lokal - t).total_seconds()
    print("roznica lokalnie minus google: %.0f s" % delta)
    print("WERDYKT:", "ZEGAR PRZESUNIETY" if abs(delta) > 120 else "zegar w normie")
except Exception as e:
    print("nie udalo sie pobrac czasu google:", type(e).__name__, str(e)[:90])

p = ROOT / "data" / "sa.json"
try:
    from google.oauth2.service_account import Credentials
    c = Credentials.from_service_account_file(
        str(p), scopes=["https://www.googleapis.com/auth/spreadsheets"])
    asercja = c._make_authorization_grant_assertion()
    if isinstance(asercja, bytes):
        asercja = asercja.decode()
    naglowek, ladunek = asercja.split(".")[:2]
    def roz(b):
        return json.loads(base64.urlsafe_b64decode(b + "=" * (-len(b) % 4)))
    h = roz(naglowek)
    d = roz(ladunek)
    print("\nnaglowek JWT:", h)
    print("iat:", datetime.fromtimestamp(d["iat"], timezone.utc).isoformat())
    print("exp:", datetime.fromtimestamp(d["exp"], timezone.utc).isoformat())
    print("waznosc:", d["exp"] - d["iat"], "s")
except Exception as e:
    print("nie zbudowano asercji:", type(e).__name__, str(e)[:120])
