# -*- coding: utf-8 -*-
"""Doklada nowe dostawy do puli i do dostawa.txt, pomija duplikaty."""
import json
import sys
from pathlib import Path

POOL = Path("data/mail_accounts.json")
DOST = Path("dostawa.txt")
OAUTH = Path("data/oauth.json")
HOST = "outlook.office365.com"


def parse(l):
    l = l.strip()
    if not l or l.count(":") < 3:
        return None
    email, rest = l.split(":", 1)
    przed, client = rest.rsplit(":", 1)
    haslo, refresh = przed.split(":", 1)
    return email.strip(), haslo.strip(), refresh.strip(), client.strip()


def main():
    pliki = [Path(p) for p in sys.argv[1:]]
    if not pliki:
        raise SystemExit("podaj plik(i) z dostawa")

    dost = ([l.strip() for l in DOST.read_text("utf-8").splitlines() if l.strip()]
            if DOST.exists() else [])
    znane = {parse(l)[0].lower() for l in dost if parse(l)}
    try:
        zrobione = {k.lower() for k in json.loads(OAUTH.read_text("utf-8") or "{}")}
    except Exception:
        zrobione = set()
    try:
        pula = [a for a in json.loads(POOL.read_text("utf-8-sig") or "[]")
                if isinstance(a, dict)]
    except Exception:
        pula = []
    w_puli = {a["email"].lower() for a in pula}

    nowe, pominiete = 0, 0
    for plik in pliki:
        for linia in plik.read_text("utf-8").splitlines():
            p = parse(linia)
            if not p:
                continue
            email, haslo, refresh, client = p
            if email.lower() in znane or email.lower() in zrobione:
                pominiete += 1
                continue
            znane.add(email.lower())
            dost.append(":".join([email, haslo, refresh, client]))
            if email.lower() not in w_puli:
                pula.append({"email": email, "pass": haslo, "host": HOST, "oauth": True})
                w_puli.add(email.lower())
                nowe += 1

    POOL.parent.mkdir(parents=True, exist_ok=True)
    POOL.write_text(json.dumps(pula, ensure_ascii=False, indent=2), "utf-8")
    DOST.write_text("\n".join(dost) + "\n", "utf-8")
    print("dodane:", nowe, "| pominiete:", pominiete,
          "| razem w puli:", len(pula), "| linii w dostawie:", len(dost))


if __name__ == "__main__":
    main()
