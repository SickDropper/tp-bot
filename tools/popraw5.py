# -*- coding: utf-8 -*-
import json
from pathlib import Path

P = {"p6-113-02": {"title": "Febră și durere de ureche la șantier"}}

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
