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


podmien("config.py", 'PROFILE_KEEP_DAYS = int(os.getenv("PROFILE_KEEP_DAYS", "90"))',
        'PROFILE_KEEP_DAYS = int(os.getenv("PROFILE_KEEP_DAYS", "3"))', "retencja 3")

# trim w orchestratorze - wciecie 12 spacji
podmien("orchestrator.py",
        "            try:\n                await ctx.close()\n"
        "            except Exception:\n                pass",
        "            try:\n                await ctx.close()\n"
        "            except Exception:\n                pass\n"
        "            try:\n                browser.trim(_profil(ident))\n"
        "            except Exception:\n                pass",
        "trim orchestrator", 2)

# sprzatanie debug w petli
podmien("scheduler.py", "def sprzataj_warm():",
        "def sprzataj_debug(dni=2):\n"
        "    import os as _os\n"
        "    import time as _t\n"
        "    katalog = config.DEBUG_DIR\n"
        "    if not _os.path.isdir(katalog):\n"
        "        return\n"
        "    prog = _t.time() - dni * 86400\n"
        "    for f in _os.listdir(katalog):\n"
        "        fp = _os.path.join(katalog, f)\n"
        "        try:\n"
        "            if _os.path.getmtime(fp) < prog:\n"
        "                _os.remove(fp)\n"
        "        except Exception:\n"
        "            pass\n\n\n"
        "def sprzataj_warm():", "sprzataj_debug")

podmien("scheduler.py", "            if licznik % 10 == 0:\n                sprzataj_warm()",
        "            if licznik % 10 == 0:\n                sprzataj_warm()\n"
        "                sprzataj_debug()", "wywolanie debug")

print("\nzmian:", zmiany)
