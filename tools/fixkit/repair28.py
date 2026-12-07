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


BLOK = ('        try:\n'
        '            await asyncio.to_thread(unique_log.bump, target["domain"], 1)\n'
        '        except Exception as e:\n'
        '            print("   [licznik]", type(e).__name__, str(e)[:120])\n')

podmien("orchestrator.py", BLOK, "", "bump z orchestratora", 2)

podmien("tools/check.py",
        '        if not post["confirmed_at"]:\n'
        '            db.mark_confirmed(post["nr"], post["id"])\n'
        '            dni = random.randint(*config.RECHECK_DAYS)',
        '        if not post["confirmed_at"]:\n'
        '            db.mark_confirmed(post["nr"], post["id"])\n'
        '            try:\n'
        '                n = await asyncio.to_thread(\n'
        '                    unique_log.bump,\n'
        '                    _pole(post["id"], ("strona", "domena")), 1)\n'
        '                print("   [licznik]", n)\n'
        '            except Exception as e:\n'
        '                print("   [licznik]", type(e).__name__, str(e)[:120])\n'
        '            dni = random.randint(*config.RECHECK_DAYS)',
        "bump przy potwierdzeniu")

print("\nzmian:", zmiany)
