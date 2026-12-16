import asyncio
import collections
import secrets
import time

import httpx

import config, db

HOSTING = ("amazon", "aws", "digitalocean", "hetzner", "ovh", "contabo",
           "google", "microsoft", "azure", "linode", "oracle", "vultr",
           "m247", "datacamp", "leaseweb", "choopa", "scaleway", "hostinger",
           "ionos", "netcup", "servers.com", "upcloud", "psychz", "colocation",
           "datacenter", "hosting", "cloud")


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
    def __init__(self, url, ip, cc, asn, identity_id, country_actual=None):
        self.url, self.ip, self.cc, self.asn = url, ip, cc, asn
        self.identity_id = identity_id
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

    async def acquire(self, cc, identity_id, forbidden_asns=(), fallback=(),
                      tries=6, mobile_first=True):
        tried = collections.Counter()
        kraje = (cc, *fallback)
        for kraj in kraje:
            if not mobile_first:
                continue
            for _ in range(max(2, tries // 2)):
                url = self.provider.build_url(kraj, secrets.token_hex(6))
                try:
                    ip, asn, actual = await self._probe(url, kraj)
                except GeoMismatch:
                    continue
                if asn in forbidden_asns or db.ip_seen(ip):
                    continue
                if self._asn_saturated(kraj, asn):
                    continue
                db.bind(ip, kraj, asn, identity_id, actual)
                return Lease(url, ip, kraj, asn, identity_id, actual)
        for country in kraje:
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
                return Lease(url, country, asn, identity_id, actual)
        raise PoolExhausted(cc)

    async def confirm(self, lease):
        """Potwierdza wyjscie. Rotujacy exit = nowe IP w tym samym kraju:
        przejmujemy je zamiast palic sesje."""
        try:
            ip, asn, _ = await self._probe(lease.url, lease.cc)
        except GeoMismatch as e:
            db.set_state(lease.ip, "drift")
            raise IpDrift(lease.ip) from e
        if ip == lease.ip:
            db.set_state(ip, "ok")
            return
        stare = lease.ip
        lease.ip = ip
        if not db.ip_seen(ip):
            db.bind(ip, lease.cc, asn or lease.asn, lease.identity_id)
        else:
            db.set_state(ip, "ok")
        db.set_state(stare, "drift")
        print("   [ip] drift", stare, "->", ip)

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
                    "http://ip-api.com/json?fields=status,countryCode,query,as,"
                    "isp,org,proxy,hosting,mobile")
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
        if not self.allow_hosting and d.get("proxy"):
            raise GeoMismatch("proxy " + asn)
        db.gb_add(0.5)
        return d["query"], asn, actual

    @staticmethod
    def _asn_saturated(cc, asn, window=6):
        return db.last_asns(cc, window).count(asn) >= 2
