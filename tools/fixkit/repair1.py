# -*- coding: utf-8 -*-
"""Naprawa po czesciowym przebiegu: prune, podwojny licznik, trigramy,
async _linki, straznicy powtarzalnosci."""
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


# --- db.py: juz zastosowane, wiec latamy bezposrednio -------------------
P = ROOT / "db.py"
s = P.read_text(encoding="utf-8")

if "COALESCE(created_at,'') < ?" not in s:
    i = s.index("def prune_outbox(")
    j = s.index("\ndef ", i + 10)
    nowa = ("def prune_outbox(keep_days=14):\n"
            "    cut = (datetime.now(timezone.utc) - timedelta(days=keep_days)).isoformat()\n"
            "    conn().execute(\"DELETE FROM outbox WHERE status='sent'\"\n"
            "                   \" AND COALESCE(created_at,'') < ?\", (cut[:10],))\n"
            "    conn().commit()\n\n")
    s = s[:i] + nowa + s[j + 1:]
    zmiany += 1
    print("  poprawiono: db.prune_outbox")

STARE = '''    t = conn().execute("SELECT done_count, cap FROM targets_state WHERE nr=?",
                       (nr,)).fetchone()
    if not t:
        return
    n = t["done_count"] + 1
    conn().execute("UPDATE posts SET state='visible', confirmed_at=?, checked_at=?"
                   " WHERE id=?", (now(), now(), post_id))
    conn().execute("INSERT INTO reviews(nr,done_at) VALUES(?,?)", (nr, now()))
    if n >= t["cap"]:
        conn().execute("UPDATE targets_state SET done_count=?, state='done'"
                       " WHERE nr=?", (n, nr))
    else:
        conn().execute("UPDATE targets_state SET done_count=? WHERE nr=?", (n, nr))
    conn().commit()
    schedule_next(nr)
'''
NOWE = '''    conn().execute("UPDATE posts SET state='visible', confirmed_at=?, checked_at=?"
                   " WHERE id=?", (now(), now(), post_id))
    conn().execute("INSERT INTO reviews(nr,done_at) VALUES(?,?)", (nr, now()))
    conn().commit()
    t = conn().execute("SELECT cap FROM targets_state WHERE nr=?", (nr,)).fetchone()
    schedule_next(nr, t["cap"] if t else 1)
'''
if "schedule_next(nr, t[" not in s:
    if STARE not in s:
        raise SystemExit("db.py: nie znaleziono ciala mark_confirmed")
    s = s.replace(STARE, NOWE, 1)
    zmiany += 1
    print("  poprawiono: db.mark_confirmed (bez podwojnego liczenia)")

STARE = '''def mark_seen(h, sig, open5, nr):
    conn().execute(
        "INSERT OR IGNORE INTO seen(h,sig,open5,nr,at) VALUES(?,?,?,?,?)",
        (h, json.dumps(sig), open5, nr, now()))
    conn().commit()
'''
NOWE = '''def mark_seen(h, sig, open5, nr, tri=None):
    conn().execute(
        "INSERT OR IGNORE INTO seen(h,sig,open5,tri,nr,at) VALUES(?,?,?,?,?,?)",
        (h, json.dumps(sig), open5, json.dumps(tri or []), nr, now()))
    conn().commit()
'''
if "def mark_seen(h, sig, open5, nr, tri=None)" not in s:
    if STARE not in s:
        raise SystemExit("db.py: nie znaleziono mark_seen")
    s = s.replace(STARE, NOWE, 1)
    zmiany += 1
    print("  poprawiono: db.mark_seen (trigramy)")

STARE = '''            out[r["h"]] = {"sig": json.loads(r["sig"] or "[]"), "open5": r["open5"]}
        except Exception:
            out[r["h"]] = {"sig": [], "open5": r["open5"]}
'''
NOWE = '''            out[r["h"]] = {"sig": json.loads(r["sig"] or "[]"),
                           "tri": json.loads(r["tri"] or "[]"),
                           "open5": r["open5"]}
        except Exception:
            out[r["h"]] = {"sig": [], "tri": [], "open5": r["open5"]}
'''
if '"tri": json.loads' not in s:
    if STARE not in s:
        raise SystemExit("db.py: nie znaleziono seen()")
    s = s.replace(STARE, NOWE, 1)
    zmiany += 1
    print("  poprawiono: db.seen (trigramy)")

if 'mark_seen(body["h"], body.get("sig") or [], body.get("open5") or "", nr)' in s:
    s = s.replace(
        'mark_seen(body["h"], body.get("sig") or [], body.get("open5") or "", nr)',
        'mark_seen(body["h"], body.get("sig") or [], body.get("open5") or "", nr,\n'
        '              body.get("tri") or [])', 1)
    zmiany += 1
    print("  poprawiono: db.note_posted (przekazanie trigramow)")

P.write_text(s, encoding="utf-8")

# --- straznicy powtarzalnosci w skryptach ------------------------------
podmien("tools/fixkit/03_outbox.py",
        'if "def push(oid)" in s and "async def astart" in s:',
        'if "created_at, key" in s:', "guard 03")

podmien("tools/fixkit/10_browser.py",
        'if "DWELL" in s:', 'if "config.TYPING_DELAY" in s:', "guard 10")

podmien("tools/fixkit/11_mailbox.py",
        'if "LIVE" in s and "mail_store" in s:', 'if "_zapisz_live" in s:',
        "guard 11")

# --- 03: prune odporny na cudzyslowy (podmiana calej funkcji) ----------
P = ROOT / "tools" / "fixkit" / "03_outbox.py"
s = P.read_text(encoding="utf-8")
if "def prune_outbox(" not in s.split("P.write_text")[0]:
    i = s.index("# usuwanie wyslanych po dacie")
    j = s.index('    "prune")', i) + len('    "prune")')
    nowy = ('# usuwanie wyslanych po dacie (podmiana calej funkcji)\n'
            'i = s.index("def prune_outbox(")\n'
            'j = s.index("\\ndef ", i + 10)\n'
            's = s[:i] + ("def prune_outbox(keep_days=14):\\n"\n'
            '             "    cut = (datetime.now(timezone.utc) - timedelta(days=keep_days)).isoformat()\\n"\n'
            '             "    conn().execute(\\"DELETE FROM outbox WHERE status=\'sent\'\\"\\n"\n'
            '             "                   \\" AND COALESCE(created_at,\'\') < ?\\", (cut[:10],))\\n"\n'
            '             "    conn().commit()\\n\\n") + s[j + 1:]')
    s = s[:i] + nowy + s[j:]
    P.write_text(s, encoding="utf-8")
    zmiany += 1
    print("  poprawiono: 03_outbox prune")

# --- 12: _linki musi byc async ----------------------------------------
podmien("tools/fixkit/12_verify.py",
        'def _linki(adres, acc):\n'
        '    if acc.get("provider") == "mailtm":\n'
        '        import asyncio\n'
        '        return asyncio.run(_linki_tm(acc))\n'
        '    return _linki_imap(adres, acc)',
        'async def _linki(adres, acc):\n'
        '    if acc.get("provider") == "mailtm":\n'
        '        return await _linki_tm(acc)\n'
        '    import asyncio\n'
        '    return await asyncio.to_thread(_linki_imap, adres, acc)',
        "12 async _linki")

podmien("tools/fixkit/12_verify.py",
        '        linki = _linki(vq["mail"], acc)',
        '        linki = await _linki(vq["mail"], acc)',
        "12 await _linki")

# --- 16: .env.example bez duplikatow ----------------------------------
podmien("tools/fixkit/16_ops.py",
        "s += '''\nMAIL_MIX=pool:3,gmail:1",
        'if "RAMP_DAYS" not in s:\n    s += \'\'\'\nMAIL_MIX=pool:3,gmail:1',
        "16 guard env a")
podmien("tools/fixkit/16_ops.py",
        "'''\ne.write_text(s, encoding=\"utf-8\")",
        "'''\n    e.write_text(s, encoding=\"utf-8\")",
        "16 guard env b")

print("\nzmian:", zmiany)
