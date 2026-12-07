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


# 1. save_mail_cred: bez nadpisywania NULL-ami (linie pojedynczo)
podmien("db.py",
        '"password=excluded.password,oauth=excluded.oauth,host=excluded.host,"',
        '"password=COALESCE(excluded.password,password),"\n'
        '        "oauth=COALESCE(excluded.oauth,oauth),host=COALESCE(excluded.host,host),"',
        "save_mail_cred password")

podmien("db.py",
        '"account_id=excluded.account_id,until=excluded.until,dead_at=NULL",',
        '"account_id=COALESCE(excluded.account_id,account_id),"\n'
        '        "until=excluded.until,dead_at=NULL",',
        "save_mail_cred account")

# 2. konto puli zostaje zuzyte (brak aliasu = ten sam adres)
podmien("mailbox.py",
        '            elif self.provider == "pool" and self.address and self._got_code:\n'
        '                release(self.address)\n',
        '',
        "pool bez release")

# 3. licznik GB w ip_pool
podmien("ip_pool.py",
        '        if not self.allow_hosting and d.get("proxy"):\n'
        '            raise GeoMismatch("proxy " + asn)\n'
        '        return d["query"], asn, actual',
        '        if not self.allow_hosting and d.get("proxy"):\n'
        '            raise GeoMismatch("proxy " + asn)\n'
        '        db.gb_add(0.5)\n'
        '        return d["query"], asn, actual',
        "gb licznik")

# 4. ostrzezenie o pustym proxy
podmien("scheduler.py",
        '    logsetup.setup()\n',
        '    logsetup.setup()\n'
        '    if not (config.PROXY_USER and config.PROXY_PASS):\n'
        '        print("[proxy] BRAK PROXY_USER/PROXY_PASS w .env - pula padnie")\n',
        "ostrzezenie proxy")

print("\nzmian:", zmiany)
