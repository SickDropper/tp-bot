# -*- coding: utf-8 -*-
TEMPLATES = {
    "evomi": ("http://{user}:{pw}_country-{ccU}_session-{sid}_sessTime-{ttl}"
              "_maxtimeout-{max}@core-residential.evomi.com:1000"),
    "brightdata": ("http://{user}-country-{cc}-session-{sid}"
                   "_sessTime-{ttl}:{pw}@brd.superproxy.io:22222"),
    "decodo": "http://{user}-country-{cc}-session-{sid}:{pw}@gate.decodo.com:7000",
    "iproyal": ("http://{user}:{pw}_country-{cc}_session-{sid}"
                "_sessTime-{ttl}@geo.iproyal.com:12321"),
}

TTL = 600
MAX = 900


class Provider:
    def __init__(self, name, user, password):
        if name not in TEMPLATES:
            raise ValueError("nieznany provider: " + name)
        self.tpl = TEMPLATES[name]
        self.user, self.password = user, password

    def build_url(self, cc, session):
        return self.tpl.format(user=self.user, pw=self.password,
                               cc=cc, ccU=cc.upper(), sid=session,
                               ttl=TTL, max=MAX)

    async def close_session(self, url):
        """Dostawcy trzymają sesję po TTL, więc zamykanie jest best-effort."""
        return None
