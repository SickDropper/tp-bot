# -*- coding: utf-8 -*-
"""Naprawa obslugi maili Outlook w tp-bot.

Uruchom z katalogu glownego repo:  python napraw_maile.py
Podglad bez zmian:                 python napraw_maile.py --dry

Naprawia:
 1. tools/xoauth.py - przywraca modul OAuth (atomiczny zapis, tolerancyjny odczyt)
 2. config.py / .env / .env.example - MAIL_PROVIDER=mix zamiast mailtm
 3. mailbox.py - filtr domenowy nie wyklucza kont OAuth (pula dziala na kazdym rynku)
 4. mailbox.py - konto bez tokena jest pomijane, nie palone
 5. mailbox.py - pool_left() liczy tylko uzywalne konta (alert nie klamie)
 6. tools/outlookvet.py - konta dodawane z flaga oauth
 7. scheduler.py - usuniety duplikat sprzataj_debug
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DRY = "--dry" in sys.argv
zmiany, bledy = 0, 0


def podmien(wzg, old, new, tag, ile=1):
    global zmiany, bledy
    p = ROOT / wzg
    if not p.exists():
        print("  BRAK PLIKU:", wzg)
        bledy += 1
        return
    s = p.read_text(encoding="utf-8")
    if old not in s:
        if new in s:
            print("  pomijam (juz poprawione):", tag)
            return
        print("  BLOK NIE ZNALEZIONY:", tag, "->", wzg)
        bledy += 1
        return
    if DRY:
        print("  [dry] podmienilbym:", tag, "->", wzg)
        zmiany += 1
        return
    shutil.copy2(p, p.with_suffix(p.suffix + ".przed-naprawa.bak"))
    p.write_text(s.replace(old, new, ile), encoding="utf-8")
    print("  poprawiono:", tag)
    zmiany += 1


def zapisz(wzg, tresc, tag):
    global zmiany
    p = ROOT / wzg
    if p.exists() and p.read_text(encoding="utf-8") == tresc:
        print("  pomijam (juz poprawione):", tag)
        return
    if DRY:
        print("  [dry] nadpisalbym:", tag, "->", wzg)
        zmiany += 1
        return
    if p.exists():
        shutil.copy2(p, p.with_suffix(p.suffix + ".przed-naprawa.bak"))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(tresc, encoding="utf-8")
    print("  poprawiono:", tag)
    zmiany += 1


def env_klucz(wzg, klucz, wartosc):
    global zmiany
    p = ROOT / wzg
    if not p.exists():
        return
    s = p.read_text(encoding="utf-8-sig", errors="replace")
    linie = s.splitlines()
    for i, l in enumerate(linie):
        if l.strip().startswith(klucz + "="):
            if l.strip() == klucz + "=" + wartosc:
                return
            linie[i] = klucz + "=" + wartosc
            break
    else:
        linie.append(klucz + "=" + wartosc)
    if DRY:
        print("  [dry] ustawilbym", klucz + "=" + wartosc, "w", wzg)
        zmiany += 1
        return
    shutil.copy2(p, p.with_suffix(p.suffix + ".przed-naprawa.bak"))
    p.write_text("\n".join(linie) + "\n", encoding="utf-8")
    print("  poprawiono:", klucz, "w", wzg)
    zmiany += 1


# ---------------------------------------------------------------- 1. xoauth.py
XOAUTH = '''# -*- coding: utf-8 -*-
"""Tokeny OAuth2 dla outlook.com. Wymienne i odswiezane w data/oauth.json."""
import asyncio
import json
import os
import time
from pathlib import Path

import httpx

CLIENT = "9e5f94bc-e8a4-4e73-b8be-63364c29d753"
SCOPE = "https://outlook.office.com/IMAP.AccessAsUser.All offline_access"
BASE = "https://login.microsoftonline.com/consumers/oauth2/v2.0"
STORE = Path("data/oauth.json")


def _load():
    try:
        t = STORE.read_text("utf-8")
        return json.loads(t) if t.strip() else {}
    except Exception:
        return {}


def _save(d):
    STORE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STORE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2), "utf-8")
    os.replace(tmp, STORE)


def _zapisz(email, d, client=CLIENT):
    baza = _load()
    baza[email.lower()] = {"refresh": d["refresh_token"], "client": client,
                           "access": d["access_token"],
                           "do": time.time() + d.get("expires_in", 3600) - 120}
    _save(baza)


async def token(email, proxy=None):
    """Zwraca wazny access token, odswiezajac go w razie potrzeby."""
    e = _load().get(email.lower())
    if not e:
        raise KeyError("brak tokena dla " + email)
    if e.get("access") and time.time() < e.get("do", 0):
        return e["access"]
    async with httpx.AsyncClient(timeout=httpx.Timeout(60.0), trust_env=False) as c:
        r = await c.post(BASE + "/token", data={
            "grant_type": "refresh_token",
            "client_id": e.get("client", CLIENT),
            "refresh_token": e["refresh"], "scope": SCOPE})
    d = r.json()
    if "access_token" not in d:
        raise RuntimeError("refresh: " + str(d.get("error", r.status_code)))
    _zapisz(email, d, e.get("client", CLIENT))
    return d["access_token"]


async def login(email, haslo, proxy=None):
    """Jednorazowy device login, gdy nie ma refresh tokena."""
    from patchright.async_api import async_playwright

    async with httpx.AsyncClient(timeout=30, trust_env=False) as c:
        r = await c.post(BASE + "/devicecode",
                         data={"client_id": CLIENT, "scope": SCOPE})
        r.raise_for_status()
        dc = r.json()

    print("kod:", dc["user_code"], "->", dc["verification_uri"])
    serwer = None
    if proxy:
        u = httpx.URL(proxy)
        serwer = {"server": u.scheme + "://" + u.host + ":" + str(u.port)}
        if u.username:
            serwer["username"] = u.username
            serwer["password"] = u.password

    async with async_playwright() as p:
        b = await p.chromium.launch(headless=False, proxy=serwer)
        page = await b.new_page()
        await page.goto(dc["verification_uri"], wait_until="domcontentloaded")
        await page.fill('input[type="email"], input[name="loginfmt"]', email)
        await page.click('input[type="submit"], button[type="submit"]')
        await page.wait_for_timeout(2500)
        await page.fill('input[type="password"], input[name="passwd"]', haslo)
        await page.click('input[type="submit"], button[type="submit"]')
        await page.wait_for_timeout(4000)
        for sel in ('input[type="submit"]', 'button:has-text("No")',
                    'button:has-text("Tak")', 'button:has-text("Yes")',
                    'button:has-text("Accept")', 'button:has-text("Akceptuj")'):
            try:
                loc = page.locator(sel).first
                if await loc.is_visible(timeout=1500):
                    await loc.click()
                    await page.wait_for_timeout(2500)
            except Exception:
                pass
        await page.wait_for_timeout(3000)
        await b.close()

    async with httpx.AsyncClient(timeout=30, trust_env=False) as c:
        for _ in range(60):
            r = await c.post(BASE + "/token", data={
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                "client_id": CLIENT, "device_code": dc["device_code"]})
            d = r.json()
            if "access_token" in d:
                _zapisz(email, d)
                return d
            if d.get("error") not in ("authorization_pending", "slow_down"):
                raise RuntimeError(d.get("error_description") or d.get("error"))
            await asyncio.sleep(d.get("interval", 5))
    raise RuntimeError("token nie przyszedl")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit("python -m tools.xoauth email haslo")
    print(asyncio.run(login(sys.argv[1], sys.argv[2])))
'''

# ------------------------------------------------------- 2. wybor skrzynki = mix
STARY_PROVIDER = 'MAIL_PROVIDER = os.getenv("MAIL_PROVIDER", "mailtm")'
NOWY_PROVIDER = 'MAIL_PROVIDER = os.getenv("MAIL_PROVIDER", "mix")'

# ------------------------------------------------------ 3. _has_token z cache
STARY_HAS = '''def _has_token(adres):
    try:
        baza = json.loads(xoauth.STORE.read_text("utf-8"))
    except Exception:
        return False
    return adres.lower() in baza'''

NOWY_HAS = '''_TOK = {"mt": None, "klucze": set()}


def _has_token(adres):
    """Czy konto ma zapisany token. Cache po mtime, zeby nie czytac pliku w petli."""
    try:
        mt = xoauth.STORE.stat().st_mtime
    except Exception:
        return False
    if _TOK["mt"] != mt:
        try:
            baza = json.loads(xoauth.STORE.read_text("utf-8") or "{}")
        except Exception:
            baza = {}
        _TOK["klucze"] = {str(k).lower() for k in baza}
        _TOK["mt"] = mt
    return adres.lower() in _TOK["klucze"]'''

# ------------------------------------------- 3b. pool_left liczy uzywalne konta
STARY_LEFT = '''def pool_left():
    try:
        konta = _read_json(_pool_path())
    except Exception:
        return 0
    return sum(1 for a in konta if isinstance(a, dict)
               and not a.get("used_at") and not a.get("failed_at"))'''

NOWY_LEFT = '''def pool_left():
    """Wolne i uzywalne konta (z tokenem). Konta bez tokena nie sa liczone."""
    try:
        konta = _read_json(_pool_path())
    except Exception:
        return 0
    return sum(1 for a in konta if isinstance(a, dict)
               and not a.get("used_at") and not a.get("failed_at")
               and (not a.get("oauth") or _has_token(str(a.get("email", "")))))'''

# ------------------------------------------------ 3c. _pool_ma_domene bez domeny
STARY_MA = '''    for a in konta:
        if not isinstance(a, dict):
            continue
        if a.get("used_at") or a.get("failed_at"):
            continue
        if a.get("oauth") and not _has_token(a.get("email", "")):
            continue
        return True
    return False'''

NOWY_MA = '''    bad = {str(d).lower() for d in bad}
    for a in konta:
        if not isinstance(a, dict):
            continue
        if a.get("used_at") or a.get("failed_at"):
            continue
        if a.get("oauth"):
            # konto OAuth: domena nie wyklucza puli, liczy sie tylko token
            if _has_token(str(a.get("email", ""))):
                return True
            continue
        if str(a.get("email", "")).split("@")[-1].lower() not in bad:
            return True
    return False'''

# ------------------------------------------------------ 3d. _pool_pick bez domeny
STARY_PICK = '''    bad = {d.lower() for d in forbidden}
    filtr = [a for a in wolne
             if str(a.get("email", "")).split("@")[-1].lower() not in bad]
    return (filtr or wolne)[0]'''

NOWY_PICK = '''    bad = {d.lower() for d in forbidden}
    # konta OAuth nie podlegaja filtrowi domenowemu - wszystkie sa na outlook.com
    swieze = [a for a in wolne if a.get("oauth")
              or str(a.get("email", "")).split("@")[-1].lower() not in bad]
    return (swieze or wolne)[0]'''

# ---------------------------------------------- 4. _pool_create odporny na brak tokena
STARY_CREATE = '''    async def _pool_create(self, forbidden):
        acc = _pool_pick(forbidden)
        user, pw = _pick(acc, USER_KEYS)[1], _pick(acc, PASS_KEYS)[1]
        self.address = acc.get("email") or user
        self._host = _host_for(acc)
        self._cred = (user, pw)
        self._oauth = bool(acc.get("oauth"))
        _pool_mark(acc, "used_at")
        db.save_mail_cred(self.address, "pool", password=pw,
                          oauth=1 if self._oauth else 0, host=self._host)
        await asyncio.to_thread(self._imap_clear)'''

NOWY_CREATE = '''    async def _pool_create(self, forbidden, attempt=0):
        acc = _pool_pick(forbidden)
        user, pw = _pick(acc, USER_KEYS)[1], _pick(acc, PASS_KEYS)[1]
        self.address = acc.get("email") or user
        self._host = _host_for(acc)
        self._cred = (user, pw)
        self._oauth = bool(acc.get("oauth"))
        try:
            await asyncio.to_thread(self._imap_clear)
        except Exception as e:
            # konto nieuzywalne (brak/odrzucony token, zle haslo): oznacz i wez nastepne
            _pool_mark(acc, "failed_at")
            print("   [pool] pomijam konto", self.address,
                  type(e).__name__, str(e)[:80])
            if attempt < 8:
                return await self._pool_create(forbidden, attempt + 1)
            raise
        _pool_mark(acc, "used_at")
        db.save_mail_cred(self.address, "pool", password=pw,
                          oauth=1 if self._oauth else 0, host=self._host)
        return self.address'''

# ------------------------------------------------- 6. outlookvet: flaga oauth
STARY_VET = 'dobre.append({"email": email, "pass": haslo, "host": a.host})'
NOWY_VET = 'dobre.append({"email": email, "pass": haslo, "host": a.host,\n                     "oauth": True})'

# --------------------------------------------------------- 7. scheduler duplikat
STARY_CALL = "                sprzataj_debug()\n                sprzataj_debug()"
NOWY_CALL = "                sprzataj_debug()"


def main():
    print("1) tools/xoauth.py - przywrocenie modulu")
    zapisz("tools/xoauth.py", XOAUTH, "xoauth jako modul")

    print("2) wybor skrzynki")
    podmien("config.py", STARY_PROVIDER, NOWY_PROVIDER, "domyslny provider = mix")
    for plik in (".env", ".env.example"):
        if (ROOT / plik).exists():
            env_klucz(plik, "MAIL_PROVIDER", "mix")
            env_klucz(plik, "MAIL_MIX", "pool:3,gmail:1")

    print("3) mailbox.py - pula bez filtra domenowego, uczciwy licznik")
    podmien("mailbox.py", STARY_HAS, NOWY_HAS, "_has_token z cache")
    podmien("mailbox.py", STARY_LEFT, NOWY_LEFT, "pool_left liczy uzywalne")
    podmien("mailbox.py", STARY_MA, NOWY_MA, "_pool_ma_domene bez domeny")
    podmien("mailbox.py", STARY_PICK, NOWY_PICK, "_pool_pick bez domeny")

    print("4) mailbox.py - konto bez tokena jest pomijane")
    podmien("mailbox.py", STARY_CREATE, NOWY_CREATE, "_pool_create odporny")

    print("5) tools/outlookvet.py - flaga oauth")
    podmien("tools/outlookvet.py", STARY_VET, NOWY_VET, "outlookvet oauth")

    print("6) scheduler.py - duplikat sprzataj_debug")
    p = ROOT / "scheduler.py"
    if p.exists():
        s = p.read_text(encoding="utf-8")
        if s.count("def sprzataj_debug(") > 1:
            pierwszy = s.index("def sprzataj_debug(")
            drugi = s.index("def sprzataj_debug(", pierwszy + 1)
            koniec = s.index("def sprzataj_warm(", drugi)
            if not DRY:
                shutil.copy2(p, p.with_suffix(p.suffix + ".przed-naprawa.bak"))
                p.write_text(s[:drugi] + s[koniec:], encoding="utf-8")
            print("  poprawiono: usuniety duplikat funkcji")
        else:
            print("  pomijam (juz poprawione): duplikat")
    podmien("scheduler.py", STARY_CALL, NOWY_CALL, "pojedyncze wywolanie")

    print("\nzmian:", zmiany, "| bledow:", bledy)
    if DRY:
        print("tryb --dry, nic nie zapisano")
        return
    if bledy:
        print("UWAGA: czesc blokow nie zostala znaleziona - sprawdz pliki recznie.")
    sprawdz()


def sprawdz():
    print("\n--- kontrola ---")
    try:
        import tools.xoauth as xo
        brak = [n for n in ("token", "login", "STORE", "_load", "CLIENT")
                if not hasattr(xo, n)]
        print("xoauth:", "OK" if not brak else "BRAK " + ", ".join(brak))
    except Exception as e:
        print("xoauth: import padl", type(e).__name__, e)
    try:
        import mailbox as mb
        for n in ("_pool_pick", "_pool_ma_domene", "pool_left"):
            if not hasattr(mb, n):
                print("mailbox: BRAK", n)
                break
        else:
            print("mailbox: OK")
        try:
            import tools.poolstat  # noqa: F401
            print("poolstat: dostepny")
        except Exception:
            pass
    except Exception as e:
        print("mailbox: import padl", type(e).__name__, str(e)[:120])
    print("\nDalej: python -m tools.poolstat  (ile kont ma token)")
    print("Potem: python -m tools.reauth 20  (zbuduj tokeny)")
    print("Na koniec: python -m tools.poolstat  (ma pokazac tokeny > 0)")


if __name__ == "__main__":
    main()
