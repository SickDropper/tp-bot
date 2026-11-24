import argparse, asyncio

import config, db
from identity import build
from ip_pool import Pool
from mailbox import Mailbox
from orchestrator import next_market
from providers import Provider
from targets import load


async def main(nr, n):
    targets = await load()
    t = next(x for x in targets if x["nr"] == nr)
    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))
    for i in range(n):
        for attempt in range(4):
            market, key = next_market(t)
            hist = db.last_identities(nr, 2)
            avoid = {r["device_id"] for r in hist}
            forbidden = {r["asn"] for r in hist}
            forbidden_domains = {r["email_domain"] for r in hist}
            ident = build(nr, market, avoid)
            lease = await pool.acquire(ident["cc"], ident["id"], forbidden)
            box = Mailbox(proxy=lease.url)
            try:
                await box.create(forbidden=forbidden_domains)
                ident["email"] = box.address
                db.assert_fresh(nr, ident, lease)
                db.record_identity(nr, ident, lease, key)
                print(i + 1, "OK", lease.asn, ident["device"]["id"],
                      ident["name"], key)
                break
            except db.Stale as e:
                if attempt == 3:
                    print(i + 1, "STALE", e)
            finally:
                await pool.burn(lease)
                await box.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--nr", type=int, required=True)
    ap.add_argument("--n", type=int, default=3)
    a = ap.parse_args()
    asyncio.run(main(a.nr, a.n))
