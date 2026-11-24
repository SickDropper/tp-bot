import secrets

import httpx

import db

HOSTING = ("amazon", "digitalocean", "hetzner", "ovh", "contabo",
           "google", "microsoft", "linode", "oracle")


class GeoMismatch(Exception):
    pass


class IpDrift(Exception):
    pass


class PoolExhausted(Exception):
    pass


class Lease:
    def __init__(self, url, ip, cc, asn):
        self.url, self.ip, self.cc, self.asn = url, ip, cc, asn

    def playwright(self):
        u = httpx.URL(self.url)
        return {"server": u.scheme + "://" + u.host + ":" + str(u.port),
                "username": u.username, "password": u.password}


class Pool:
    def __init__(self, provider, allow_hosting=False):
        self.provider = provider
        self.allow_hosting = allow_hosting

    async def acquire(self, cc, identity_id, forbidden_asns=(), tries=10):
        for _ in range(tries):
            url = self.provider.build_url(cc, secrets.token_hex(6))
            try:
                ip, asn = await self._probe(url, cc)
            except GeoMismatch:
                continue
            if asn in forbidden_asns:
                continue
            if db.ip_seen(ip):
                continue
            if self._asn_saturated(cc, asn):
                continue
            db.bind(ip, cc, asn, identity_id)
            return Lease(url, ip, cc, asn)
        raise PoolExhausted(cc)

    async def confirm(self, lease):
        ip, _ = await self._probe(lease.url, lease.cc)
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
        try:
            async with httpx.AsyncClient(proxy=url, timeout=15) as c:
                r = await c.get(
                    "http://ip-api.com/json?fields=status,countryCode,query,as")
            d = r.json()
        except Exception as e:
            raise GeoMismatch("probe: " + type(e).__name__)
        if d.get("status") != "success":
            raise GeoMismatch("probe failed")
        if d.get("countryCode", "").lower() != cc:
            raise GeoMismatch(d.get("countryCode"))
        asn = d.get("as", "")
        if not self.allow_hosting and any(h in asn.lower() for h in HOSTING):
            raise GeoMismatch("hosting " + asn)
        return d["query"], asn

    @staticmethod
    def _asn_saturated(cc, asn, window=3):
        return db.last_asns(cc, window).count(asn) >= 2
