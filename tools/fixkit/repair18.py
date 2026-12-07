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


podmien("db.py",
        "def seen():\n    out = {}",
        "def _lista(v):\n"
        "    if not v:\n"
        "        return []\n"
        "    try:\n"
        "        x = json.loads(v)\n"
        "        for _ in range(3):\n"
        "            if not isinstance(x, str):\n"
        "                break\n"
        "            x = json.loads(x)\n"
        "        return x if isinstance(x, list) else []\n"
        "    except Exception:\n"
        "        return []\n\n\n"
        "def seen():\n    out = {}",
        "helper _lista")

podmien("db.py",
        '            out[r["h"]] = {"sig": json.loads(r["sig"] or "[]"),\n'
        '                           "tri": json.loads(r["tri"] or "[]"),',
        '            out[r["h"]] = {"sig": _lista(r["sig"]),\n'
        '                           "tri": _lista(r["tri"]),',
        "seen przez _lista")

podmien("content.py",
        "        try:\n"
        "            other = set(v.get(\"sig\") or [])\n"
        "        except Exception:\n"
        "            continue",
        "        other = v.get(\"sig\") or []\n"
        "        if isinstance(other, str):\n"
        "            try:\n"
        "                other = json.loads(other)\n"
        "            except Exception:\n"
        "                other = []\n"
        "        if isinstance(other, str) or not isinstance(other, (list, set)):\n"
        "            continue\n"
        "        other = set(other)",
        "unique odporny na string")

print("\nzmian:", zmiany)
