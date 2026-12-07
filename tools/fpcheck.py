import argparse, asyncio, shutil

import browser, config, identity
from ip_pool import Pool, PoolExhausted
from providers import Provider
from targets import MARKETS


async def main(cc, n):
    market = next(m for m in MARKETS.values() if m["cc"] == cc)
    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))
    hashes, fails = set(), 0
    for i in range(n):
        ident = identity.build(0, market)
        lease = None
        ctx = None
        try:
            lease = await pool.acquire(cc, ident["id"])
            ctx = await browser.launch(ident, lease)
            hashes.add(ident["canvas_hash"])
            print(i + 1, ident["device"]["id"], ident["canvas_hash"][-12:], "OK")
        except PoolExhausted:
            fails += 1
            print(i + 1, "FAIL pula pusta")
        except Exception as e:
            fails += 1
            print(i + 1, "FAIL", type(e).__name__, str(e)[:120])
        finally:
            if ctx:
                try:
                    await ctx.close()
                except Exception:
                    pass
            if lease:
                try:
                    await pool.burn(lease)
                except Exception:
                    pass
            shutil.rmtree(config.PROFILE_DIR + "/" + ident["id"], ignore_errors=True)
    print("unikalne:", len(hashes), "bledy:", fails)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--country", default="pl")
    ap.add_argument("--n", type=int, default=5)
    a = ap.parse_args()
    async def _run():
        try:
            await main(a.country, a.n)
        finally:
            await browser.shutdown()

    asyncio.run(_run())
