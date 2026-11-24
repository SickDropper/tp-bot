# -*- coding: utf-8 -*-
TEMPLATES = {
    "evomi": ("http://{user}:{pw}_country-{ccU}_session-{sid}_sessTime-30_maxtimeout-120@core-residential.evomi.com:1000", 1800),
    "brightdata": ("http://{user}-country-{cc}-session-{sid}:{pw}@brd.superproxy.io:22222", 1800),
    "decodo": ("http://{user}-country-{cc}-session-{sid}:{pw}@gate.decodo.com:7000", 1800),
    "iproyal": ("http://{user}:{pw}_country-{cc}_session-{sid}@geo.iproyal.com:12321", 1800),
}


class Provider:
    def __init__(self, name, user, password):
        if name not in TEMPLATES:
            raise ValueError("nieznany provider: " + name)
        self.tpl, self.ttl = TEMPLATES[name]
        self.user, self.password = user, password

    def build_url(self, cc, session):
        return self.tpl.format(user=self.user, pw=self.password,
                               cc=cc, ccU=cc.upper(), sid=session)

    async def close_session(self, url):
        return None
