# -*- coding: utf-8 -*-
"""Scala bank tygodniowy i waliduje przed zapisem content_bank.json."""
import asyncio
import glob
import json
import re
import sys
from pathlib import Path

from targets import load

BANK = Path("content_bank.json")
CZESC = Path("bank")
MIN_NA_DOMENE = 5
DL_MIN, DL_MAX = 165, 1200
H_RE = re.compile(r"[a-z0-9]{1,6}-\d+-\d+")


def bledy_wpisu(t, e):
    b = []
    if not H_RE.fullmatch(str(e.get("h", ""))):
        b.append("zle h: " + repr(e.get("h")))
    if e.get("stars") not in (3, 4, 5):
        b.append("gwiazdki: " + repr(e.get("stars")))
    for pole in ("text", "title"):
        v = str(e.get(pole, ""))
        if "-" in v or "–" in v:
            b.append(pole + ": myslnik")
        if not v.strip():
            b.append(pole + ": puste")
    dl = len(str(e.get("text", "")))
    if not DL_MIN <= dl <= DL_MAX:
        b.append("dlugosc " + str(dl))
    if e.get("lang") != t["market"]["lang"]:
        b.append("lang " + str(e.get("lang")) + " != " + t["market"]["lang"])
    return b


async def main():
    pliki = sorted(glob.glob(str(CZESC / "*.json")))
    if not pliki:
        raise SystemExit("brak plikow w bank/")

    bank = {}
    for p in pliki:
        dane = json.loads(Path(p).read_text("utf-8"))
        for nr, wpisy in dane.items():
            if nr in bank:
                raise SystemExit("nr " + nr + " jest w dwoch plikach: " + p)
            bank[nr] = wpisy

    cele = {str(t["nr"]): t for t in await load()}
    krytyczne, miekkie, teksty, hashe, tytuly = [], [], {}, {}, {}
    for nr, wpisy in bank.items():
        if nr not in cele:
            krytyczne.append(nr + ": nie ma takiego targetu")
            continue
        if len(wpisy) < MIN_NA_DOMENE:
            krytyczne.append(nr + ": " + str(len(wpisy)) + " wpisow")
        for e in wpisy:
            for b in bledy_wpisu(cele[nr], e):
                cel = krytyczne if "dlugosc" not in b else miekkie
                cel.append(nr + " " + str(e.get("h")) + ": " + b)
            teksty.setdefault(e["text"], []).append(e["h"])
            hashe.setdefault(e["h"], []).append(nr)
            tytuly.setdefault(e["title"].lower(), []).append(e["h"])

    for h, nry in hashe.items():
        if len(nry) > 1:
            krytyczne.insert(0, "h " + h + " powtorzone w " + ",".join(nry))
    for txt, hs in teksty.items():
        if len(hs) > 1:
            krytyczne.insert(0, "tekst powtorzony: " + ",".join(hs))
    for ty, hs in tytuly.items():
        if len(hs) > 1:
            krytyczne.insert(0, "tytul powtorzony: " + ty)

    braki = sorted(nr for nr in cele if nr not in bank)
    wpisow = sum(len(v) for v in bank.values())
    print("targetow:", len(bank), "| wpisow:", wpisow, "| unikalnych:", len(teksty))
    if braki:
        print("brakuje targetow (" + str(len(braki)) + "): " + ",".join(braki[:25]))

    if krytyczne:
        print("\nBLEDY (" + str(len(krytyczne)) + "):")
        for p in krytyczne[:60]:
            print("  ", p)
    if miekkie:
        print("\ndlugosc poza zakresem (" + str(len(miekkie)) + "):")
        for p in miekkie[:15]:
            print("  ", p)

    if krytyczne:
        print("\nnie zapisano")
        sys.exit(1)

    BANK.write_text(json.dumps(bank, ensure_ascii=False, indent=1), "utf-8")
    print("\nzapisano", BANK, "|", len(bank), "targetow")


if __name__ == "__main__":
    asyncio.run(main())
