# -*- coding: utf-8 -*-
import hashlib, json, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
E = {}
for line in (ROOT / ".env").read_text(encoding="utf-8-sig", errors="replace").splitlines():
    if "=" in line and not line.strip().startswith("#"):
        k, v = line.split("=", 1)
        E[k.strip().upper()] = v.strip().strip('"').strip("'")
print("SA_KEY_PATH:", E.get("SA_KEY_PATH"))

pliki = sorted(set(list((ROOT / "data").glob("*.json"))
                   + list((ROOT / "data" / "keys").glob("*.json"))))
for p in pliki:
    st = p.stat()
    try:
        d = json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception:
        continue
    if not isinstance(d, dict) or "private_key" not in d:
        continue

    print("\n===", p.relative_to(ROOT), st.st_size, "bajtow",
          "| zmiana:", time.strftime("%Y-%m-%d %H:%M", time.localtime(st.st_mtime)))
    print("   sha256:", hashlib.sha256(p.read_bytes()).hexdigest()[:32])
    print("   typ:", d.get("type"), "| mail:", d.get("client_email"))
    print("   project:", d.get("project_id"), "| kid:", d.get("private_key_id"))
    pk = d.get("private_key") or ""
    print("   klucz dlugosc:", len(pk), "| nowe linie:", pk.count("\n"),
          "| poczatek:", repr(pk[:31]))
    try:
        from cryptography.hazmat.primitives import serialization
        k = serialization.load_pem_private_key(pk.encode(), password=None)
        print("   PEM parsuje sie:", k.key_size, "bit")
    except Exception as e:
        print("   PEM NIE parsuje:", type(e).__name__, str(e)[:90])
    try:
        from google.oauth2.service_account import Credentials
        from google.auth.transport.requests import Request
        c = Credentials.from_service_account_file(
            str(p), scopes=["https://www.googleapis.com/auth/spreadsheets"])
        c.refresh(Request())
        print("   TOKEN OK")
    except Exception as e:
        print("   TOKEN BLAD:", type(e).__name__, str(e)[:120])
