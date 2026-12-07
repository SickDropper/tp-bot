import argparse
import asyncio

import browser
import config
from ip_pool import Pool
from orchestrator import one_review
from providers import Provider
from targets import load


async def main(nr):
    targets = await load()
    t = next(x for x in targets if x["nr"] == nr)
    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))
    print("target:", t["domain"], t["market"]["locale"], "dryrun:", config.DRYRUN)
    try:
        print("wynik:", await one_review(t, pool))
    finally:
        p = await browser.playwright()
        await p.stop()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--nr", type=int, required=True)
    a = ap.parse_args()
    async def _run():
        try:
            await main(a.nr)
        finally:
            await browser.shutdown()

    asyncio.run(_run())
