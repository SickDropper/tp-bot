import asyncio

import config
from ip_pool import Pool
from orchestrator import one_review
from providers import Provider
from targets import load

PROBY = 3


async def main():
    t = [x for x in await load() if x["nr"] == 1][0]
    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))
    for i in range(1, PROBY + 1):
        print("=== proba", i, "===")
        try:
            print(await one_review(t, pool))
            return
        except Exception as e:
            print("!!! ", type(e).__name__, str(e)[:200])
            if i < PROBY:
                await asyncio.sleep(5)
    print("wszystkie proby nieudane")


if __name__ == "__main__":
    asyncio.run(main())
