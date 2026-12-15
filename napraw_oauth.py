# -*- coding: utf-8 -*-
"""Naprawa obslugi pustego data/oauth.json i tolerancyjnego odczytu puli."""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DRY = "--dry" in sys.argv
zmiany = 0


def podmien(wzg, old, new, tag):
    global zmiany
    p = ROOT / wzg
    if not p.exists():
        print("  BRAK PLIKU:", wzg)
        return
    s = p.read_text(encoding="utf-8")
    if old not in s:
        print("  pomijam (brak bloku / juz poprawione):", tag)
        return
    if DRY:
        print("  [dry]", tag)
        zmiany += 1
        return
    shutil.copy2(p, p.with_suffix(p.suffix + ".przed-naprawa.bak"))
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    print("  poprawiono:", tag)
    zmiany += 1


# 1. plik tokenow: pusty/uszkodzony -> {}
oa = ROOT / "data" / "oauth.json"
oa.parent.mkdir(parents=True, exist_ok=True)
tresc = oa.read_text(encoding="utf-8-sig", errors="replace") if oa.exists() else ""
try:
    dane = json.loads(tresc) if tresc.strip() else None
except Exception:
    dane = None
if not isinstance(dane, dict):
    print("1) data/oauth.json:", "pusty" if not tresc.strip() else "uszkodzony",
          "-> normalizuje do {}")
    if not DRY:
        if oa.exists() and tresc.strip():
            shutil.copy2(oa, oa.with_suffix(".json.przed-naprawa.bak"))
        oa.write_text("{}\n", encoding="utf-8")
        zmiany += 1
else:
    print("1) data/oauth.json: OK,", len(dane), "tokenow")

# 2. oauthvet: import xoauth
podmien("tools/oauthvet.py",
        "from pathlib import Path\n\nimport httpx",
        "from pathlib import Path\n\nimport httpx\n\nimport tools.xoauth as xoauth",
        "oauthvet: import xoauth")

# 3. oauthvet: lista sprawdzonych bez surowego json.loads
podmien("tools/oauthvet.py",
        '''    zrobione = ({k.lower() for k in json.loads(OAUTH.read_text("utf-8"))}
                if OAUTH.exists() else set())''',
        "    zrobione = {k.lower() for k in xoauth._load()}",
        "oauthvet: zrobione z xoauth._load")

# 4. oauthvet: zapis tokenu przez atomowy _zapis
podmien("tools/oauthvet.py",
        '''def zapisz_oauth(email, d, client):
    baza = json.loads(OAUTH.read_text("utf-8")) if OAUTH.exists() else {}
    baza[email.lower()] = {"refresh": d["refresh_token"], "client": client,
                           "access": d["access_token"],
                           "do": time.time() + d.get("expires_in", 3600) - 120}
    OAUTH.parent.mkdir(parents=True, exist_ok=True)
    OAUTH.write_text(json.dumps(baza, ensure_ascii=False, indent=2), "utf-8")''',
        '''def zapisz_oauth(email, d, client):
    xoauth._zapis(email, d, client)''',
        "oauthvet: zapis tokenu przez _zapis")

# 5. oauthvet: tolerancyjny odczyt puli
podmien("tools/oauthvet.py",
        '''def dopisz_pule(email, haslo):
    pula = json.loads(OUT.read_text("utf-8")) if OUT.exists() else []''',
        '''def _wczytaj_pule():
    try:
        dane = json.loads(OUT.read_text(encoding="utf-8-sig") or "[]")
        if isinstance(dane, list):
            return [a for a in dane if isinstance(a, dict)]
    except Exception:
        pass
    return []


def dopisz_pule(email, haslo):
    pula = _wczytaj_pule()''',
        "oauthvet: tolerancyjny odczyt puli")

# 6. oauthvet: podsumowanie bez surowego json.loads
podmien("tools/oauthvet.py",
        '''    print("pula:", len(json.loads(OUT.read_text("utf-8"))) if OUT.exists() else 0)''',
        '''    pula = _wczytaj_pule()
    print("pula:", len(pula))
    if pula:
        OUT.write_text(json.dumps(pula, ensure_ascii=False, indent=2), "utf-8")''',
        "oauthvet: podsumowanie puli")

# 7. poolbuild: ten sam wzorzec
podmien("tools/poolbuild.py",
        '''    zrobione = ({k.lower() for k in json.loads(OAUTH.read_text("utf-8"))}
                if OAUTH.exists() else set())''',
        '''    try:
        zrobione = {k.lower() for k in json.loads(OAUTH.read_text("utf-8") or "{}")}
    except Exception:
        zrobione = set()''',
        "poolbuild: tolerancyjny odczyt tokenow")

# 8. poolbuild: tolerancyjny odczyt puli
podmien("tools/poolbuild.py",
        '    pula = json.loads(POOL.read_text("utf-8")) if POOL.exists() else []',
        '''    try:
        pula = [a for a in json.loads(POOL.read_text("utf-8-sig") or "[]")
                if isinstance(a, dict)]
    except Exception:
        pula = []''',
        "poolbuild: tolerancyjny odczyt puli")

print("\nzmian:", zmiany)
if DRY:
    print("tryb --dry, nic nie zapisano")
    sys.exit(0)

print("\n--- kontrola ---")
try:
    import tools.xoauth as xo
    print("xoauth._load() ->", len(xo._load()), "tokenow")
except Exception as e:
    print("xoauth: PADL", type(e).__name__, e)
try:
    import tools.oauthvet  # noqa: F401
    print("oauthvet: importuje sie")
except Exception as e:
    print("oauthvet: PADL", type(e).__name__, str(e)[:120])
print("\nDalej: .venv\\Scripts\\python.exe -m tools.oauthvet dostawa.txt 20")
