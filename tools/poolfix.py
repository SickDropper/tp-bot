# -*- coding: utf-8 -*-
"""Sprawdza i przepisuje plik puli w czystej postaci."""
import json
from pathlib import Path

import mailbox

path = Path(mailbox._pool_path())
konta = mailbox._read_json(path)
dobre, zle = [], 0
for a in konta:
    if isinstance(a, dict) and "@" in str(a.get("email", "")):
        dobre.append(a)
    else:
        zle += 1
mailbox._zapis(path, dobre)
wolne = sum(1 for a in dobre if not a.get("used_at") and not a.get("failed_at"))
print("konta:", len(dobre), "| odrzucone:", zle, "| wolne:", wolne)
