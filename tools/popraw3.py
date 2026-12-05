# -*- coding: utf-8 -*-
import json
from pathlib import Path

P = {
    "p3-85-06": {"text": "Трети път тази година и все същата история с гърлото. Този път мина найбързо, защото не трябваше да пътувам. Попълних формуляра в почивката от телефона, отговорът дойде преди края на почивката. Рецепта за десет дни с указание за гаргара. Цената остана същата."},
}

for plik in sorted(Path("bank").glob("*.json")):
    d = json.loads(plik.read_text("utf-8"))
    zm = 0
    for wpisy in d.values():
        for e in wpisy:
            z = P.get(e["h"])
            if z:
                e.update(z)
                zm += 1
    if zm:
        plik.write_text(json.dumps(d, ensure_ascii=False, indent=1), "utf-8")
        print(plik, "zmian:", zm)
print("gotowe")
