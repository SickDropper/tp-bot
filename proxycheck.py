import asyncio

import httpx

import config
from providers import Provider


async def main():
    print("provider:", config.PROVIDER)
    print("user:", repr(config.PROXY_USER), "| dlugosc hasla:", len(config.PROXY_PASS))
    url = Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS).build_url(
        "pl", "diag000000")
    print("url:", url.replace(config.PROXY_PASS or "x", "***"))
    try:
        async with httpx.AsyncClient(proxy=url, timeout=25) as c:
            r = await c.get("http://ip-api.com/json?fields=status,countryCode,query,as")
        print("HTTP", r.status_code, r.text[:300])
    except Exception as e:
        print("EXC", type(e).__name__, str(e)[:300])


asyncio.run(main())
