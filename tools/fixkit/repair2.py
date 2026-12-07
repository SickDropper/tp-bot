# -*- coding: utf-8 -*-
"""Poprawki po przebiegu: guard 04, fonty w probe, languages w szablonie."""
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


# 1. guard 04 - marker istnieje tylko po latce
podmien("tools/fixkit/04_orchestrator.py",
        'if "zostaw = False" in s and "await browser.signup(page, ident, code_task)" in s:',
        'if \'db.warm_drop(ident["id"], "used")\\n        zostaw = True\' in s:',
        "guard 04")

# 2. browser: przekazanie languages do szablonu
podmien("browser.py",
        '        "major": \'"\' + major + \'"\',\n    }',
        '        "major": \'"\' + major + \'"\',\n'
        '        "languages": json.dumps([ident["locale"], ident["lang"], "en"]),\n    }',
        "browser languages")

# 3. README: wlasciwa sciezka schema_check
podmien("tools/fixkit/README.md",
        "`python -m tools.schema_check`",
        "`python -m tools.fixkit.schema_check`",
        "README sciezka")

print("\nzmian:", zmiany)
