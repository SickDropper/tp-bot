# -*- coding: utf-8 -*-
"""Dopisuje pole lang do banku na podstawie kolumny Rynek."""
import asyncio
import json
from pathlib import Path

from targets import load

SRC = Path("content_bank_src.json")
OUT = Path("content_bank.json")


async def main():
    targets = await load()
    mapa = {str(t["nr"]): t["market"]["lang"] for t in targets}
    b = json.loads(SRC.read_text("utf-8"))

    bez_mapy, zmienione, poprawione = [], 0, 0
    for nr, wpisy in b.items():
        lang = mapa.get(nr)
        if not lang:
            bez_mapy.append(nr)
            continue
        for c in wpisy:
            stare = c.get("lang")
            if stare and stare != lang:
                poprawione += 1
            c["lang"] = lang
            zmienione += 1

    OUT.write_text(json.dumps(b, ensure_ascii=False, indent=2), "utf-8")

    luki = sorted(set(mapa) - set(b), key=int)
    print("targetow w banku:", len(b))
    print("bez mapy rynku:", len(bez_mapy), bez_mapy[:10])
    print("targetow bez wpisow:", len(luki), luki[:10])
    print("wpisow ostemplowanych:", zmienione, "| poprawionych:", poprawione)
    print("zapisane:", OUT)


if __name__ == "__main__":
    asyncio.run(main())
