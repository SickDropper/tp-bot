# -*- coding: utf-8 -*-
"""Uzupelnia pule ze wszystkich linii dostawa.txt."""
import json
from pathlib import Path

POOL = Path("data/mail_accounts.json")
DOST = Path("dostawa.txt")
HOST = "outlook.office365.com"


def parse(l):
    l = l.strip()
    if not l or l.count(":") < 3:
        return None
    email, rest = l.split(":", 1)
    przed, _client = rest.rsplit(":", 1)
    haslo, _refresh = przed.split(":", 1)
    return email.strip(), haslo.strip()


def main():
    if not DOST.exists():
        raise SystemExit("brak dostawa.txt")
    pula = json.loads(POOL.read_text("utf-8")) if POOL.exists() else []
    znane = {a["email"].lower() for a in pula}

    dodane, zle = 0, 0
    for linia in DOST.read_text("utf-8").splitlines():
        p = parse(linia)
        if not p:
            if linia.strip():
                zle += 1
            continue
        email, haslo = p
        if email.lower() in znane:
            continue
        znane.add(email.lower())
        pula.append({"email": email, "pass": haslo, "host": HOST, "oauth": True})
        dodane += 1

    POOL.parent.mkdir(parents=True, exist_ok=True)
    POOL.write_text(json.dumps(pula, ensure_ascii=False, indent=2), "utf-8")
    print("dodane:", dodane, "| zle linie:", zle, "| razem w puli:", len(pula))


if __name__ == "__main__":
    main()
