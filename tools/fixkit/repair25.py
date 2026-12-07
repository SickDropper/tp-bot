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


podmien("config.py", 'WARM_TARGET = int(os.getenv("WARM_TARGET", "4"))',
        'WARM_TARGET = int(os.getenv("WARM_TARGET", "30"))', "warm target")
podmien("config.py", 'WARM_BROWSE_MIN = int(os.getenv("WARM_BROWSE_MIN", "2"))',
        'WARM_BROWSE_MIN = int(os.getenv("WARM_BROWSE_MIN", "1"))', "warm browse min")
podmien("config.py", 'WARM_TTL_DAYS = int(os.getenv("WARM_TTL_DAYS", "12"))',
        'WARM_TTL_DAYS = int(os.getenv("WARM_TTL_DAYS", "21"))', "warm ttl")


def env_ustaw(klucz, wartosc):
    global zmiany
    p = ROOT / ".env"
    s = p.read_text(encoding="utf-8")
    linie = [l for l in s.splitlines() if not l.startswith(klucz + "=")]
    linie.append(klucz + "=" + wartosc)
    p.write_text("\n".join(linie) + "\n", encoding="utf-8")
    zmiany += 1
    print("  ustawiono .env:", klucz, "=", wartosc)


env_ustaw("WARM_TARGET", "30")
env_ustaw("WARM_BROWSE_MIN", "1")
env_ustaw("WARM_TTL_DAYS", "21")

print("\nzmian:", zmiany)
