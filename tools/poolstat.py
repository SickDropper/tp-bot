# -*- coding: utf-8 -*-
"""Statystyka puli maili: ile kont, ile z tokenem OAuth, ile zablokowanych."""
import argparse
import json
from collections import Counter
from pathlib import Path

POOL = Path("data/mail_accounts.json")
OAUTH = Path("data/oauth.json")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--unfail", action="store_true")
    a = ap.parse_args()

    konta = json.loads(POOL.read_text(encoding="utf-8-sig"))
    try:
        tokeny = json.loads(OAUTH.read_text(encoding="utf-8"))
    except Exception:
        tokeny = {}

    wolne = [k for k in konta if not k.get("used_at") and not k.get("failed_at")]
    uzyte = [k for k in konta if k.get("used_at")]
    martwe = [k for k in konta if k.get("failed_at")]

    z_tokenem = [k for k in wolne if k["email"].lower() in tokeny]
    oauth_bez = [k for k in wolne if k.get("oauth") and k["email"].lower() not in tokeny]
    plain = [k for k in wolne if not k.get("oauth")]

    print("wszystkie:", len(konta))
    print("uzyte:", len(uzyte), "| oznaczone failed_at:", len(martwe))
    print("wolne:", len(wolne))
    print("  z tokenem OAuth:", len(z_tokenem))
    print("  oauth bez tokenu:", len(oauth_bez))
    print("  bez oauth (haslo):", len(plain))
    print("tokeny w oauth.json:", len(tokeny))
    print("domeny:", dict(Counter(k["email"].split("@")[-1].lower()
                                  for k in konta).most_common(10)))

    if a.unfail and martwe:
        for k in martwe:
            k.pop("failed_at", None)
        POOL.write_text(json.dumps(konta, ensure_ascii=False, indent=2),
                        encoding="utf-8")
        print("zdjeto failed_at z", len(martwe), "kont")


if __name__ == "__main__":
    main()
