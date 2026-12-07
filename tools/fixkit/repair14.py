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


podmien("db.py",
        'def bind(ip, cc, asn, identity_id, country_actual=None):\n',
        'def bind(ip, cc, asn, identity_id, country_actual=None):\n'
        '    # tozsamosc moze wrocic (weryfikacja, kontrola) - zwalniamy stary slot,\n'
        '    # zostawiajac wiersz, zeby stary IP nie wrocil do obiegu\n'
        '    conn().execute("UPDATE leases SET identity_id=NULL WHERE identity_id=?",\n'
        '                   (identity_id,))\n',
        "bind zwalnia slot")

podmien("tools/check.py",
        '    link = await _rozwiąż(page, post)\n    if link:',
        '    if wynik == "oczekuje":\n'
        '        nxt = (_now() + timedelta(hours=2)).isoformat(timespec="seconds")\n'
        '        db.conn().execute("UPDATE posts SET check_at=? WHERE id=?",\n'
        '                          (nxt, post["id"]))\n'
        '        db.conn().commit()\n'
        '        return "oczekuje (autor)"\n'
        '    link = await _rozwiąż(page, post)\n    if link:',
        "oczekuje bez szukania publicznego")

print("\nzmian:", zmiany)
