import asyncio, json, sys
from pathlib import Path

import tools.xoauth as xoauth

POOL = Path("data/mail_accounts.json")


def _ile():
    try:
        return len(xoauth._load())
    except Exception:
        return 0


async def main(limit):
    pula = json.loads(POOL.read_text("utf-8"))
    cele = [a for a in pula if a.get("oauth") and a.get("pass")][:limit]
    print("do autoryzacji:", len(cele))
    ok = pad = 0
    for i, a in enumerate(cele, 1):
        try:
            await xoauth.login(a["email"], a["pass"])
            ok += 1
            print("[%d/%d] OK %s" % (i, len(cele), a["email"]))
        except Exception as e:
            pad += 1
            print("[%d/%d] PAD %s %s: %s" % (i, len(cele), a["email"],
                                             type(e).__name__, str(e)[:80]))
        if i % 10 == 0:
            print("-- ok %d pad %d tokenow %d" % (ok, pad, _ile()))
    print("koniec: ok %d pad %d tokenow %d" % (ok, pad, _ile()))


if __name__ == "__main__":
    asyncio.run(main(int(sys.argv[1]) if len(sys.argv) > 1 else 3))
