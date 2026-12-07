# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
zmiany = 0


def podmien(path, old, new, tag, ile=1):
    global zmiany
    p = ROOT / path
    s = p.read_text(encoding="utf-8")
    if old not in s:
        print("  pomijam (brak bloku):", tag)
        return
    p.write_text(s.replace(old, new, ile), encoding="utf-8")
    zmiany += 1
    print("  poprawiono:", tag)


# ---------- alerty ----------
(ROOT / "alerts.py").write_text('''# -*- coding: utf-8 -*-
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
            f.write(linia + "\\n")
    except Exception:
        pass
    print("\\n" + "!" * 60)
    print("ALERT:", linia)
    print("!" * 60 + "\\n")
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
''', encoding="utf-8")
zmiany += 1
print("  dodano: alerts.py")

podmien("db.py",
        "CREATE TABLE IF NOT EXISTS gb_usage (day TEXT PRIMARY KEY, mb REAL DEFAULT 0);",
        "CREATE TABLE IF NOT EXISTS gb_usage (day TEXT PRIMARY KEY, mb REAL DEFAULT 0);\n"
        "CREATE TABLE IF NOT EXISTS alerts (tag TEXT PRIMARY KEY, msg TEXT,"
        " at TEXT, active INTEGER DEFAULT 1);",
        "tabela alerts")

podmien("db.py",
        "def gb_add(mb):",
        "def alert_add(tag, msg):\n"
        "    conn().execute(\"INSERT OR REPLACE INTO alerts(tag,msg,at,active)\"\n"
        "                   \" VALUES(?,?,?,1)\", (tag, msg, now()))\n"
        "    conn().commit()\n\n\n"
        "def alert_active(tag):\n"
        "    return conn().execute(\"SELECT 1 FROM alerts WHERE tag=? AND active=1\",\n"
        "                          (tag,)).fetchone() is not None\n\n\n"
        "def alert_resolve(tag):\n"
        "    conn().execute(\"UPDATE alerts SET active=0 WHERE tag=?\", (tag,))\n"
        "    conn().commit()\n\n\n"
        "def gb_add(mb):",
        "funkcje alertow")

# ---------- harmonogram ----------
podmien("config.py",
        'MAX_PER_DAY = int(os.getenv("MAX_PER_DAY", "110"))',
        'MAX_PER_DAY = int(os.getenv("MAX_PER_DAY", "300"))', "max per day")
podmien("config.py",
        'SPACING = (int(os.getenv("SPACING_MIN", "40")), int(os.getenv("SPACING_MAX", "110")))',
        'SPACING = (int(os.getenv("SPACING_MIN", "10")), int(os.getenv("SPACING_MAX", "25")))',
        "spacing")
podmien("config.py",
        'GB_ALARM_GB = float(os.getenv("GB_ALARM_GB", "40"))',
        'GB_ALARM_GB = float(os.getenv("GB_ALARM_GB", "120"))', "gb alarm")

podmien("config.py", 'MAX_TRI_REUSE = int(os.getenv("MAX_TRI_REUSE", "3"))',
        'MAX_TRI_REUSE = int(os.getenv("MAX_TRI_REUSE", "3"))\n'
        'PER_WEEK = int(os.getenv("PER_WEEK", "15"))\n'
        'MIN_GAP_H = (float(os.getenv("MIN_GAP_H_MIN", "6")),\n'
        '             float(os.getenv("MIN_GAP_H_MAX", "11")))\n'
        'RAMP_WEEK1 = int(os.getenv("RAMP_WEEK1", "3"))\n'
        'RAMP_WEEK2 = int(os.getenv("RAMP_WEEK2", "8"))\n'
        'CHECK_PENDING_H = float(os.getenv("CHECK_PENDING_H", "12"))\n'
        'MAIL_ALERT_AT = tuple(int(x) for x in\n'
        '                      os.getenv("MAIL_ALERT_AT", "200,50,0").split(",") if x.strip())',
        "parametry wolumenu")

podmien("db.py",
        '        "   (CASE WHEN COALESCE(first_seen,\'\') > ? THEN 1 ELSE 99 END)"\n'
        '        " AND NOT EXISTS (SELECT 1 FROM posts p WHERE p.nr=targets_state.nr"\n'
        '        "   AND p.state=\'posted\')"\n'
        '        " ORDER BY next_due_at LIMIT ?",\n'
        '        (now(), ramp, limit * 4)).fetchall()',
        '        "   (CASE WHEN COALESCE(first_seen,\'\') > ? THEN ?"\n'
        '        "         WHEN COALESCE(first_seen,\'\') > ? THEN ?"\n'
        '        "         ELSE ? END)"\n'
        '        " AND (last_done_at IS NULL OR last_done_at <= ?)"\n'
        '        " ORDER BY next_due_at LIMIT ?",\n'
        '        (now(), ramp, config.RAMP_WEEK1, ramp2, config.RAMP_WEEK2,\n'
        '         config.PER_WEEK, gap, limit * 4)).fetchall()',
        "due_targets wolumen")

podmien("db.py",
        '    ramp = (datetime.now(timezone.utc)\n'
        '            - timedelta(days=config.RAMP_DAYS)).isoformat()',
        '    ramp = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()\n'
        '    ramp2 = (datetime.now(timezone.utc) - timedelta(days=14)).isoformat()\n'
        '    gap = (datetime.now(timezone.utc)\n'
        '           - timedelta(hours=config.MIN_GAP_H[0])).isoformat()',
        "due_targets progi")

podmien("db.py",
        '    nxt = (datetime.now(timezone.utc)\n'
        '           + timedelta(hours=config.POST_CHECK_H)).isoformat()',
        '    nxt = (datetime.now(timezone.utc)\n'
        '           + timedelta(hours=random.uniform(*config.MIN_GAP_H))).isoformat()',
        "note_posted odstep")

podmien("db.py",
        '    else:\n'
        '        days = 5 + n * 2 + random.uniform(0, 5)\n'
        '        nxt = (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()\n'
        '        conn().execute(\n'
        '            "UPDATE targets_state SET done_count=?, last_done_at=?, next_due_at=?"\n'
        '            " WHERE nr=?", (n, now(), nxt, nr))',
        '    else:\n'
        '        godz = random.uniform(*config.MIN_GAP_H)\n'
        '        nxt = (datetime.now(timezone.utc) + timedelta(hours=godz)).isoformat()\n'
        '        conn().execute(\n'
        '            "UPDATE targets_state SET done_count=?, last_done_at=?, next_due_at=?"\n'
        '            " WHERE nr=?", (n, now(), nxt, nr))',
        "schedule_next odstep")

podmien("targets.py",
        'def cap_for(t):\n    return 4 + (int(t.get("nr", 0)) % 2)',
        'def cap_for(t):\n    return 60', "cap 60")

# ---------- czestsza kontrola przy wolumenie ----------
podmien("tools/check.py",
        '        nxt = (_now() + timedelta(hours=2)).isoformat(timespec="seconds")',
        '        nxt = (_now() + timedelta(hours=config.CHECK_PENDING_H)\n'
        '               ).isoformat(timespec="seconds")', "kadencja autora")
podmien("tools/check.py",
        '    nxt = (_now() + timedelta(hours=2)).isoformat(timespec="seconds")',
        '    nxt = (_now() + timedelta(hours=config.CHECK_PENDING_H)\n'
        '           ).isoformat(timespec="seconds")', "kadencja publiczna")
podmien("tools/check.py",
        '            nxt = (_now() + timedelta(hours=6)).isoformat(timespec="seconds")',
        '            nxt = (_now() + timedelta(hours=config.CHECK_PENDING_H)\n'
        '                   ).isoformat(timespec="seconds")', "kadencja url")

# ---------- alerty w puli i schedulerze ----------
podmien("mailbox.py", "import config\nimport db", "import alerts\nimport config\nimport db",
        "import alerts")
podmien("mailbox.py",
        '    if not wolne:\n        raise MailPoolEmpty("pula maili wyczerpana")',
        '    if not wolne:\n'
        '        alerts.alert("mail_pool_0", "pula maili wyczerpana")\n'
        '        raise MailPoolEmpty("pula maili wyczerpana")',
        "alert przy pustej puli")
podmien("mailbox.py",
        "def _pool_mark(acc, pole):",
        "def pool_left():\n"
        "    try:\n"
        "        konta = _read_json(_pool_path())\n"
        "    except Exception:\n"
        "        return 0\n"
        "    return sum(1 for a in konta if isinstance(a, dict)\n"
        "               and not a.get(\"used_at\") and not a.get(\"failed_at\"))\n\n\n"
        "def _pool_mark(acc, pole):",
        "pool_left")

podmien("scheduler.py", "import config, db, logsetup, verify, warmbrowse",
        "import alerts, config, db, logsetup, verify, warmbrowse", "import alerts sch")
podmien("scheduler.py",
        "def sprzataj_warm():",
        "def sprawdz_maile():\n"
        "    ile = mailbox.pool_left()\n"
        "    if ile > max(config.MAIL_ALERT_AT):\n"
        "        for prog in config.MAIL_ALERT_AT:\n"
        "            alerts.resolve(\"mail_pool_\" + str(prog))\n"
        "        return\n"
        "    for prog in config.MAIL_ALERT_AT:\n"
        "        if ile <= prog:\n"
        "            alerts.alert(\"mail_pool_\" + str(prog),\n"
        "                         \"zostalo \" + str(ile) + \" kont w puli\")\n\n\n"
        "def sprzataj_warm():", "sprawdz_maile")
podmien("scheduler.py", "import config, db, logsetup, verify, warmbrowse",
        "import alerts, config, db, logsetup, mailbox, verify, warmbrowse",
        "import mailbox sch")
podmien("scheduler.py",
        "        db.prune_outbox()\n",
        "        db.prune_outbox()\n        sprawdz_maile()\n", "wywolanie alertu")
podmien("scheduler.py",
        "        except PoolExhausted:",
        "        except mailbox.MailPoolEmpty:\n"
        "            alerts.alert(\"mail_pool_0\", \"pula maili wyczerpana\")\n"
        "            db.quarantine(t[\"nr\"], 6)\n"
        "        except PoolExhausted:", "alert w petli")

podmien(".env.example", "MAX_PER_DAY=110", "MAX_PER_DAY=300", "env max")
podmien(".env.example", "SPACING_MIN=40", "SPACING_MIN=10", "env sp min")
podmien(".env.example", "SPACING_MAX=110", "SPACING_MAX=25", "env sp max")
podmien(".env.example", "GB_ALARM_GB=40", "GB_ALARM_GB=120", "env gb")
podmien(".env.example", "MAX_TRI_REUSE=3",
        "MAX_TRI_REUSE=3\nPER_WEEK=15\nMIN_GAP_H_MIN=6\nMIN_GAP_H_MAX=11\n"
        "RAMP_WEEK1=3\nRAMP_WEEK2=8\nCHECK_PENDING_H=12\nMAIL_ALERT_AT=200,50,0",
        "env wolumen")

(ROOT / "tools" / "fixkit" / "alert_test.py").write_text(
    "# -*- coding: utf-8 -*-\nimport alerts\n\n"
    "alerts.alert('test', 'alert testowy', raz=False)\n"
    "print('jesli widziales baner i wpis w data/ALERTY.log, dziala')\n",
    encoding="utf-8")
zmiany += 1
print("  dodano: alert_test.py")

print("\nzmian:", zmiany)
