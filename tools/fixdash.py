# -*- coding: utf-8 -*-
import json
from pathlib import Path

import config

FIX = {
    "w49-111-05": "Done fast, then a wait of three quarters of an hour.",
    "w49-32-11": "A pergunta foi útil, mas a emissão se arrastou durante horas.",
    "w49-114-04": "Am rămas blocat la descriere, am primit indicație.",
    "w49-116-03": "Credeam că durează, a fost rezolvat în patru minute.",
    "w49-116-12": "Formularul a căzut la trimitere și am luat totul de la capăt.",
}


def main():
    p = Path(config.CONTENT_BANK)
    d = json.loads(p.read_text("utf-8"))
    n = 0
    for items in d.values():
        for it in items:
            if it.get("h") in FIX:
                it["text"] = FIX[it["h"]]
                n += 1
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), "utf-8")
    print("poprawione:", n)


if __name__ == "__main__":
    main()
