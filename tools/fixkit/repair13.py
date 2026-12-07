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


podmien("tools/check.py",
        '    if not post["identity_id"]:\n        return None',
        '    ident_id = post["identity_id"]\n'
        '    if not ident_id:\n'
        '        r = db.conn().execute(\n'
        '            "SELECT json_extract(payload,\'$.email\') e FROM outbox"\n'
        '            " WHERE json_extract(payload,\'$.post_id\')=? LIMIT 1",\n'
        '            (post["id"],)).fetchone()\n'
        '        if r and r["e"]:\n'
        '            i = db.conn().execute("SELECT id FROM identities WHERE email=?"\n'
        '                                  " ORDER BY created_at DESC LIMIT 1",\n'
        '                                  (r["e"],)).fetchone()\n'
        '            ident_id = i["id"] if i else None\n'
        '    if not ident_id:\n'
        '        return None',
        "fallback identity")

podmien("tools/check.py",
        '    row = db.conn().execute("SELECT * FROM identities WHERE id=?",\n'
        '                            (post["identity_id"],)).fetchone()',
        '    row = db.conn().execute("SELECT * FROM identities WHERE id=?",\n'
        '                            (ident_id,)).fetchone()',
        "uzyj ident_id")

podmien("tools/check.py",
        '        "SELECT market FROM target_history WHERE identity_id=?"\n'
        '        " ORDER BY id DESC LIMIT 1", (post["identity_id"],)).fetchone()',
        '        "SELECT market FROM target_history WHERE identity_id=?"\n'
        '        " ORDER BY id DESC LIMIT 1", (ident_id,)).fetchone()',
        "market z ident_id")

(ROOT / "tools" / "fixkit" / "backfill_identity.py").write_text(
    "# -*- coding: utf-8 -*-\n"
    "import json\n"
    "import os\n\n"
    "import config, db\n\n"
    "POST = 17\n"
    "row = db.conn().execute(\n"
    "    \"SELECT payload FROM outbox WHERE json_extract(payload,'$.post_id')=? LIMIT 1\",\n"
    "    (POST,)).fetchone()\n"
    "if not row:\n"
    "    raise SystemExit('brak payloadu dla posta')\n"
    "mail = json.loads(row['payload'])['email']\n"
    "ident = db.conn().execute(\n"
    "    'SELECT id FROM identities WHERE email=? ORDER BY created_at DESC LIMIT 1',\n"
    "    (mail,)).fetchone()\n"
    "if not ident:\n"
    "    raise SystemExit('brak tozsamosci dla ' + mail)\n"
    "db.conn().execute('UPDATE posts SET identity_id=? WHERE id=?',\n"
    "                  (ident['id'], POST))\n"
    "db.conn().commit()\n"
    "profil = os.path.join(config.PROFILE_DIR, ident['id'])\n"
    "print('identity:', ident['id'], '| profil istnieje:', os.path.isdir(profil))\n",
    encoding="utf-8")
zmiany += 1
print("  dodano: backfill_identity.py")

print("\nzmian:", zmiany)
