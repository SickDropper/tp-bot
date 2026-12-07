# -*- coding: utf-8 -*-
import db

c = db.conn()
n = c.execute("UPDATE verify_queue SET state='gone',"
              " note='brak danych skrzynki' WHERE state='wait'"
              " AND mail NOT IN (SELECT email FROM mail_store)").rowcount
c.commit()
print('zamkniete:', n)
