import asyncio
import collections
import secrets
import time

import httpx

import config, db

HOSTING = ("amazon", "digitalocean", "hetzner", "ovh", "contabo",
           "google", "microsoft", "linode", "oracle")


class GeoMismatch(Exception):
    pass


class IpDrift(Exception):
    pass


class PoolExhausted(Exception):
    pass


class _Gate:
    """ip-api.com darmowe 45 req/min."""

    def __init__(self, gap):
        self.gap = gap
        self.last = 0.0
        self._lock = asyncio.Lock()

    async def wait(self):
        async with self._lock:
            delta = time.monotonic() - self.last
            if delta < self.gap:
                await asyncio.sleep(self.gap - delta)
            self.last = time.monotonic()


class Lease:
    def __init__(self, url, ip, cc, asn, country_actual=None):
        self.url, self.ip, self.cc, self.asn = url, ip, cc, asn
        self.country_actual = country_actual or cc

    def playwright(self):
        u = httpx.URL(self.url)
        return {"server": u.scheme + "://" + u.host + ":" + str(u.port),
                "username": u.username, "password": u.password}


class Pool:
    def __init__(self, provider, allow_hosting=False):
        self.provider = provider
        self.allow_hosting = allow_hosting
        self._gate = _Gate(config.PROXY_PROBE_MIN_GAP)

    async def acquire(self, cc, identity_id, forbidden_asns=(), fallback=(), tries=6):
        tried = collections.Counter()
        for country in (cc, *fallback):
            for _ in range(tries):
                tried[country] += 1
                url = self.provider.build_url(country, secrets.token_hex(6))
                try:
                    ip, asn, actual = await self._probe(url, country)
                except GeoMismatch:
                    continue
                if asn in forbidden_asns:
                    continue
                if db.ip_seen(ip):
                    continue
                if self._asn_saturated(country, asn):
                    continue
                db.bind(ip, country, asn, identity_id, actual)
                if country != cc:
                    print("   [geo] fallback", cc, "->", country)
                return Lease(url, ip, country, asn, actual)
        raise PoolExhausted(cc)

    async def confirm(self, lease):
        ip, _, _ = await self._probe(lease.url, lease.cc)
        if ip != lease.ip:
            db.set_state(lease.ip, "drift")
            raise IpDrift(lease.ip)
        db.set_state(lease.ip, "ok")

    async def burn(self, lease):
        try:
            await self.provider.close_session(lease.url)
        finally:
            db.burn(lease.ip)

    async def _probe(self, url, cc):
        await self._gate.wait()
        try:
            async with httpx.AsyncClient(proxy=url, timeout=15) as c:
                r = await c.get(
                    "http://ip-api.com/json?fields=status,countryCode,query,as")
            d = r.json()
        except Exception as e:
            raise GeoMismatch("probe: " + type(e).__name__)
        if d.get("status") != "success":
            raise GeoMismatch("probe failed")
        actual = d.get("countryCode", "").lower()
        if actual != cc:
            raise GeoMismatch(actual)
        asn = d.get("as", "")
        if not self.allow_hosting and any(h in asn.lower() for h in HOSTING):
            raise GeoMismatch("hosting " + asn)
        return d["query"], asn, actual

    @staticmethod
    def _asn_saturated(cc, asn, window=3):
        return db.last_asns(cc, window).count(asn) >= 2
