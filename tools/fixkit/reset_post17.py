# -*- coding: utf-8 -*-
import db

c = db.conn()
c.execute("UPDATE posts SET state='posted', confirmed_at=NULL, checked_at=NULL,"
          " check_at=? WHERE id=17", (db.now(),))
c.execute("UPDATE targets_state SET done_count=0, next_due_at=? WHERE nr=1",
          (db.now(),))
c.execute("DELETE FROM reviews WHERE id=(SELECT MAX(id) FROM reviews WHERE nr=1)")
c.execute("UPDATE verify_queue SET state='wait', tries=3 WHERE id=1")
c.commit()
print('post 17 przywrocony do posted, done_count=0')
