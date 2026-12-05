# -*- coding: utf-8 -*-
import json
from pathlib import Path

P = {
    "p1-22-06": {"text": "Potrzebowałam maści na bliznę pooperacyjną, która się przerosła i ciągnęła przy ruchu. Opisałam to dokładnie, z czasem od zabiegu. Dostałam receptę i zalecenie masażu blizny. Kod przyszedł po dziesięciu minutach. Po dwóch tygodniach blizna jest wyraźnie gładsza."},
    "p2-41-03": {"title": "Cinco medicamentos de mi padre juntos"},
    "p2-30-07": {"text": "A dose veio diferente da que costumo tomar e tive de confirmar na farmácia. A farmacêutica reparou e telefonou ao centro. Perdi uma manhã e voltei no dia seguinte. O processo em si é rápido. Falta perguntar pela dose habitual."},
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
