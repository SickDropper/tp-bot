# -*- coding: utf-8 -*-
import json
from pathlib import Path

P = Path("content_bank.json")
raw = P.read_text("utf-8")

best = None
pos = 0
while True:
    i = raw.find("\n    }", pos)
    if i < 0:
        break
    cand = raw[: i + 6] + "\n  ]\n}"
    try:
        obj = json.loads(cand)
        best = obj
    except Exception:
        pass
    pos = i + 1

if best is None:
    raise SystemExit("nie udalo sie naprawic")

P.write_text(json.dumps(best, ensure_ascii=False, indent=2), "utf-8")
print("klucze:", len(best), "| wpisy:", sum(len(v) for v in best.values()))
print("ostatni klucz:", max(best, key=lambda k: int(k)))
