# -*- coding: utf-8 -*-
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


# przy znanej tozsamosci sprawdzenie autorem jest mocniejsze niz publiczne
podmien("tools/check.py",
        "        if proba == 1:\n"
        "            break\n"
        "        nowy = await _rozwiąż(page, post)\n"
        "        if not nowy:\n"
        "            break\n"
        "        url = nowy",
        "        if proba == 1 or post[\"identity_id\"]:\n"
        "            break\n"
        "        nowy = await _rozwiąż(page, post)\n"
        "        if not nowy:\n"
        "            break\n"
        "        url = nowy",
        "bez publicznego przy tozsamosci")

# zwolnienie sterownika po sprawdzeniu autorem
podmien("tools/check.py",
        "        try:\n            await pool.burn(lease)\n"
        "        except Exception:\n            pass\n\n\nasync def _czekaj_na_profil",
        "        try:\n            await pool.burn(lease)\n"
        "        except Exception:\n            pass\n"
        "        try:\n            await browser.shutdown()\n"
        "        except Exception:\n            pass\n\n\nasync def _czekaj_na_profil",
        "shutdown autora")

podmien("tools/fixkit/check_now.py",
        "    finally:\n        try:\n            await ctx.close()",
        "    finally:\n        try:\n            await browser.shutdown()\n"
        "        except Exception:\n            pass\n        try:\n            await ctx.close()",
        "shutdown check_now")

podmien("tools/fixkit/check_now.py",
        "import db\nimport tools.check as chk",
        "import browser\nimport db\nimport tools.check as chk",
        "import browser")

print("\nzmian:", zmiany)
