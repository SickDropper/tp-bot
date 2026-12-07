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


podmien("browser.py",
        "def reset_driver():\n",
        "async def shutdown():\n"
        "    global _p, _major\n"
        "    if _p is not None:\n"
        "        try:\n"
        "            await _p.stop()\n"
        "        except Exception:\n"
        "            pass\n"
        "    _p = None\n"
        "    _major = None\n\n\n"
        "def reset_driver():\n",
        "browser shutdown")

podmien("tools/fpcheck.py",
        "    asyncio.run(main(a.country, a.n))",
        "    async def _run():\n"
        "        try:\n"
        "            await main(a.country, a.n)\n"
        "        finally:\n"
        "            await browser.shutdown()\n\n"
        "    asyncio.run(_run())",
        "fpcheck shutdown")

podmien("tools/dryrun.py",
        "    asyncio.run(main(a.nr))",
        "    async def _run():\n"
        "        try:\n"
        "            await main(a.nr)\n"
        "        finally:\n"
        "            await browser.shutdown()\n\n"
        "    asyncio.run(_run())",
        "dryrun shutdown")

print("\nzmian:", zmiany)
