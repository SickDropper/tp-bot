# -*- coding: utf-8 -*-
"""Alerty: plik, baner w konsoli, dzwiek, flaga w bazie."""
import os
from datetime import datetime

import db

PLIK = "data/ALERTY.log"


def alert(tag, msg, raz=True):
    if raz and db.alert_active(tag):
        return
    linia = datetime.now().strftime("%Y-%m-%d %H:%M:%S") + " [" + tag + "] " + msg
    try:
        os.makedirs("data", exist_ok=True)
        with open(PLIK, "a", encoding="utf-8") as f:
            f.write(linia + "\n")
    except Exception:
        pass
    print("\n" + "!" * 60)
    print("ALERT:", linia)
    print("!" * 60 + "\n")
    try:
        import winsound
        winsound.MessageBeep()
    except Exception:
        pass
    try:
        db.alert_add(tag, msg)
    except Exception:
        pass


def resolve(tag):
    try:
        db.alert_resolve(tag)
    except Exception:
        pass
