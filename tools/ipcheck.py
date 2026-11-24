import argparse, asyncio, secrets

import config
from ip_pool import Pool, PoolExhausted
from providers import Provider


async def main(cc, n):
    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))
    seen = []
    for i in range(n):
        try:
            lease = await pool.acquire(cc, "probe-" + cc + "-" + secrets.token_hex(4))
        except PoolExhausted:
            print("pula pusta po", i)
            break
        seen.append(lease.ip)
        print(i + 1, lease.ip, lease.asn)
        await pool.burn(lease)
    print("unikalne:", len(set(seen)), "z", len(seen))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--country", required=True)
    ap.add_argument("--n", type=int, default=10)
    a = ap.parse_args()
    asyncio.run(main(a.country, a.n))
