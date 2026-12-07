# -*- coding: utf-8 -*-
import db

c = db.conn()
print('targety:', c.execute('select count(*) from targets_state').fetchone()[0])
print('do przestawienia:', c.execute(
    'select count(*) from targets_state where first_seen is not null').fetchone()[0])
if '--teraz' in __import__('sys').argv:
    c.execute('update targets_state set first_seen=?, done_week=0', (db.now(),))
    c.commit()
    print('first_seen przestawione na teraz - rampa 3/8/15 aktywna')
else:
    print('dodaj --teraz, zeby wykonac')
