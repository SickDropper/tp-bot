# -*- coding: utf-8 -*-
"""Oznacza nieuzyte konta outlook jako martwe, zeby zostaly tylko gmailowe.

python oznacz_outlook.py --dry
python oznacz_outlook.py
"""
import sys

import db

DRY = "--dry" in sys.argv


def main():
    c = db.conn()
    rows = c.execute("SELECT email FROM identities WHERE state IN ('warm','prepped')"
                     " AND email LIKE '%@outlook.com'").fetchall()
    print("do oznaczenia:", len(rows))
    for r in rows[:20]:
        print("  ", r["email"])
    if DRY:
        print("tryb --dry, nic nie zmieniono")
        return
    c.execute("UPDATE identities SET state='dead' WHERE state IN ('warm','prepped')"
              " AND email LIKE '%@outlook.com'")
    c.commit()
    print("oznaczone jako dead:", len(rows))
    print("konta gotowe do prepa:", len(db.prep_ready(100)))
    print("po prepie:", sum(1 for _ in c.execute(
        "SELECT 1 FROM identities WHERE state='prepped'")))


if __name__ == "__main__":
    main()
