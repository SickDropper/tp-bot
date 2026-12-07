# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
zmiany = 0


def podmien(path, old, new, tag):
    global zmiany
    p = ROOT / path
    s = p.read_text(encoding="utf-8")
    if old not in s:
        print("  pomijam (brak bloku):", tag)
        return
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    zmiany += 1
    print("  poprawiono:", tag)


# 1. check.py: potwierdzenie liczy do capa
podmien("tools/check.py",
        '        db.mark_visible(post["nr"], post["id"])\n'
        '        if not post["confirmed_at"]:\n',
        '        db.mark_visible(post["nr"], post["id"])\n'
        '        if not post["confirmed_at"]:\n'
        '            db.mark_confirmed(post["nr"], post["id"])\n',
        "check mark_confirmed")

# 2. mail.tm zapisuje dane do bazy
podmien("mailbox.py",
        '                self.address, self._pwd = addr, pwd\n'
        '                await self._tm_auth()\n'
        '                self._zapisz_live()',
        '                self.address, self._pwd = addr, pwd\n'
        '                await self._tm_auth()\n'
        '                db.save_mail_cred(addr, "mailtm", password=pwd)\n'
        '                self._zapisz_live()',
        "mailtm creds")

# 3. save_mail_cred nie nadpisuje NULL-ami
podmien("db.py",
        '" ON CONFLICT(email) DO UPDATE SET provider=excluded.provider,"\n'
        '"password=excluded.password,oauth=excluded.oauth,host=excluded.host,"\n'
        '"account_id=excluded.account_id,until=excluded.until,dead_at=NULL",',
        '" ON CONFLICT(email) DO UPDATE SET provider=excluded.provider,"\n'
        '"password=COALESCE(excluded.password,password),"\n'
        '"oauth=COALESCE(excluded.oauth,oauth),"\n'
        '"host=COALESCE(excluded.host,host),"\n'
        '"account_id=COALESCE(excluded.account_id,account_id),"\n'
        '"until=excluded.until,dead_at=NULL",',
        "save_mail_cred COALESCE")

# 4. orchestrator: zbędny blok (mailbox juz zapisal prawdziwe dane)
podmien("orchestrator.py",
        '        db.verify_add(ident["id"], pid, ident["email"], url)\n'
        '        zostaw = True\n'
        '        if ident.get("mail_kind") in ("pool", "gmail"):\n'
        '            db.save_mail_cred(ident["email"], ident["mail_kind"],\n'
        '                              password=ident.get("mail_pw"),\n'
        '                              oauth=1 if ident.get("mail_kind") == "gmail" else 0,\n'
        '                              host=ident.get("mail_host"),\n'
        '                              account_id=ident.get("mail_id"))',
        '        db.verify_add(ident["id"], pid, ident["email"], url)\n'
        '        zostaw = True',
        "orchestrator bez zapisu creds")

# 5. fill_review: sprawdzenie, czy tekst wszedl
podmien("browser.py",
        '    await _wpisz(page, "textarea", body["text"])\n',
        '    await _wpisz(page, "textarea", body["text"])\n'
        '    try:\n'
        '        if not await page.locator("textarea").first.input_value():\n'
        '            await _fill(page, ["textarea"], body["text"])\n'
        '    except Exception:\n'
        '        pass\n',
        "fill_review kontrola")

# 6. logsetup: printy tez do pliku, z rotacja
(ROOT / "logsetup.py").write_text('''# -*- coding: utf-8 -*-
import sys
from pathlib import Path

PLIK = Path("logs") / "bot.log"
MAX = 8 * 1024 * 1024


class _Tee:
    def __init__(self, *strumienie):
        self.strumienie = strumienie

    def write(self, dane):
        for s in self.strumienie:
            try:
                s.write(dane)
            except Exception:
                pass

    def flush(self):
        for s in self.strumienie:
            try:
                s.flush()
            except Exception:
                pass

    def isatty(self):
        return False


def setup():
    PLIK.parent.mkdir(exist_ok=True)
    if PLIK.exists() and PLIK.stat().st_size > MAX:
        for i in range(4, 0, -1):
            stare = PLIK.with_suffix(".log." + str(i))
            if stare.exists():
                stare.replace(PLIK.with_suffix(".log." + str(i + 1)))
        PLIK.replace(PLIK.with_suffix(".log.1"))
    plik = open(PLIK, "a", encoding="utf-8", buffering=1)
    sys.stdout = _Tee(sys.__stdout__, plik)
    sys.stderr = _Tee(sys.__stderr__, plik)
    return plik


def get(name):
    return name
''', encoding="utf-8")
zmiany += 1
print("  poprawiono: logsetup (tee + rotacja)")

print("\nzmian:", zmiany)
