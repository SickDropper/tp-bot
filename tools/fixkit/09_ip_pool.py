# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / "ip_pool.py"
s = P.read_text(encoding="utf-8")

if "ipqualityscore" in s.lower() or "m247" in s:
    raise SystemExit("ip_pool.py: juz latany")

s = s.replace('''HOSTING = ("amazon", "digitalocean", "hetzner", "ovh", "contabo",
           "google", "microsoft", "linode", "oracle")''',
'''HOSTING = ("amazon", "aws", "digitalocean", "hetzner", "ovh", "contabo",
           "google", "microsoft", "azure", "linode", "oracle", "vultr",
           "m247", "datacamp", "leaseweb", "choopa", "scaleway", "hostinger",
           "ionos", "netcup", "servers.com", "upcloud", "psychz", "colocation",
           "datacenter", "hosting", "cloud")''')

s = s.replace('''                r = await c.get(
                    "http://ip-api.com/json?fields=status,countryCode,query,as")''',
'''                r = await c.get(
                    "http://ip-api.com/json?fields=status,countryCode,query,as,"
                    "isp,org,proxy,hosting,mobile")''')

s = s.replace('''        if not self.allow_hosting and any(h in asn.lower() for h in HOSTING):
            raise GeoMismatch("hosting " + asn)
        return d["query"], asn, actual''',
'''        if not self.allow_hosting and any(h in asn.lower() for h in HOSTING):
            raise GeoMismatch("hosting " + asn)
        if not self.allow_hosting and d.get("proxy"):
            raise GeoMismatch("proxy " + asn)
        return d["query"], asn, actual''')

s = s.replace('''    @staticmethod
    def _asn_saturated(cc, asn, window=3):
        return db.last_asns(cc, window).count(asn) >= 2''',
'''    @staticmethod
    def _asn_saturated(cc, asn, window=6):
        return db.last_asns(cc, window).count(asn) >= 2''')

# pierwszy przebieg tylko po laczu mobilnym
s = s.replace('''    async def acquire(self, cc, identity_id, forbidden_asns=(), fallback=(), tries=6):
        tried = collections.Counter()
        for country in (cc, *fallback):
            for _ in range(tries):''',
'''    async def acquire(self, cc, identity_id, forbidden_asns=(), fallback=(),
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
                return Lease(url, ip, kraj, asn, actual)
        for country in kraje:
            for _ in range(tries):''')

P.write_text(s, encoding="utf-8")
print("ip_pool.py: reputacja, mobile, okno ASN 6")
