# -*- coding: utf-8 -*-
import json
import os

import config, db

POST = 17
row = db.conn().execute(
    "SELECT payload FROM outbox WHERE json_extract(payload,'$.post_id')=? LIMIT 1",
    (POST,)).fetchone()
if not row:
    raise SystemExit('brak payloadu dla posta')
mail = json.loads(row['payload'])['email']
ident = db.conn().execute(
    'SELECT id FROM identities WHERE email=? ORDER BY created_at DESC LIMIT 1',
    (mail,)).fetchone()
if not ident:
    raise SystemExit('brak tozsamosci dla ' + mail)
db.conn().execute('UPDATE posts SET identity_id=? WHERE id=?',
                  (ident['id'], POST))
db.conn().commit()
profil = os.path.join(config.PROFILE_DIR, ident['id'])
print('identity:', ident['id'], '| profil istnieje:', os.path.isdir(profil))
