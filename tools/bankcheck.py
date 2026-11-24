import json
import re
import sys

import content
from targets import MARKETS, load
import asyncio

TWINS = {82: 102, 83: 103, 84: 104}


def words(text, n=8):
    return " ".join(re.findall(r"\w+", text.lower())[:n])


async def main():
    targets = {t["nr"]: t for t in await load()}
    problems = []
    for nr, entries in content.BANK.items():
        nr = int(nr)
        if nr not in targets:
            problems.append(str(nr) + ": nie ma takiego targetu")
            continue
        lang = targets[nr]["market"]["lang"]
        if len(entries) < 5:
            problems.append(str(nr) + ": tylko " + str(len(entries)) + " wariantow")
        seen = set()
        for e in entries:
            if e["h"] in seen:
                problems.append(str(nr) + ": duplikat h " + e["h"])
            seen.add(e["h"])
            if e.get("lang") != lang:
                problems.append(str(nr) + ": lang " + str(e.get("lang")) +
                                " != " + lang)
            if not 150 <= len(e["text"]) <= 900:
                problems.append(str(nr) + ": dlugosc " + str(len(e["text"])))
    for a, b in TWINS.items():
        if str(a) in content.BANK and str(b) in content.BANK:
            wa = {words(e["text"]) for e in content.BANK[str(a)]}
            wb = {words(e["text"]) for e in content.BANK[str(b)]}
            dup = wa & wb
            if dup:
                problems.append("blizniak " + str(a) + "/" + str(b) +
                                ": " + str(len(dup)) + " powtorzen")
    if problems:
        print("PROBLEMY (" + str(len(problems)) + "):")
        for p in problems[:40]:
            print(" ", p)
        sys.exit(1)
    print("OK:", len(content.BANK), "targetow")


asyncio.run(main())
