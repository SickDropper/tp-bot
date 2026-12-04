"""Diagnostyka /users/connect tak samo, jak robi to bot.

Buduje tozsamosc z targetu 1, bierze lease i uruchamia browser.launch.
Dump przed i po klikie. Bez konta mailowego.
"""
from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

import browser
import config
from ip_pool import Pool
from orchestrator import build, next_market
from providers import Provider
from targets import load

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "debug"
URL = "https://www.trustpilot.com/users/connect"

DUMP = """() => {
  const info = e => ({
    tag: e.tagName.toLowerCase(),
    type: e.type || '', name: e.name || '', id: e.id || '',
    ph: e.placeholder || '', aria: e.getAttribute('aria-label') || '',
    cls: String(e.className || '').slice(0, 80),
    vis: !!(e.offsetWidth || e.offsetHeight)
  });
  const ins = [...document.querySelectorAll('input, textarea, select')].map(info);
  const btns = [...document.querySelectorAll('button, [role="button"], a')]
    .map(e => ({t: (e.innerText || '').trim().slice(0, 60),
                n: e.getAttribute('name') || '',
                href: e.getAttribute('href') || '',
                aria: e.getAttribute('aria-label') || '',
                vis: !!(e.offsetWidth || e.offsetHeight)}))
    .filter(x => x.t || x.n || x.aria);
  const frames = [...document.querySelectorAll('iframe')]
    .map(e => ({src: e.src, vis: !!(e.offsetWidth || e.offsetHeight)}));
  return {url: location.href, title: document.title, ins, btns, frames,
          text: ((document.body && document.body.innerText) || '').slice(0, 1200)};
}"""


async def dump(page, tag):
    OUT.mkdir(parents=True, exist_ok=True)
    data = await page.evaluate(DUMP)
    print("\n=== " + tag + " ===")
    print(json.dumps(data, ensure_ascii=False, indent=1))
    try:
        html = await page.content()
        (OUT / ("connect-" + tag + ".html")).write_text(html, encoding="utf-8")
        print("[html]", OUT / ("connect-" + tag + ".html"))
    except Exception as e:
        print("[html] blad", e)


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nr", type=int, default=1)
    ap.add_argument("--proby", type=int, default=3)
    args = ap.parse_args()

    t = [x for x in await load() if x["nr"] == args.nr][0]
    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))

    for nr in range(args.proby):
        market, key = next_market(t)
        ident = build(t["nr"], market, set())
        print("\n[ident]", ident["id"], "[cc]", ident["cc"], "[rynek]", key)

        try:
            lease = await pool.acquire(ident["cc"], ident["id"], set())
        except Exception as e:
            print("[proxy]", type(e).__name__, str(e)[:120])
            continue
        ident["ip"] = lease.ip
        print("[ip]", lease.ip)

        ctx = None
        try:
            ctx = await browser.launch(ident, lease)
        except Exception as e:
            print("[launch]", type(e).__name__, str(e)[:160])
            try:
                await pool.burn(lease)
            except Exception:
                pass
            continue

        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        try:
            await browser._goto(page, URL, wait_until="domcontentloaded",
                                timeout=90000)
            await page.wait_for_timeout(4000)
            await browser.dismiss_consent(page)
        except Exception as e:
            print("[goto]", type(e).__name__, str(e)[:160])
            try:
                await ctx.close()
            except Exception:
                pass
            try:
                await pool.burn(lease)
            except Exception:
                pass
            continue

        await dump(page, "before")

        clicked = False
        for sel in ('button[name="reveal-email-flow"]',
                    'button:has-text("Continue with email")',
                    'button:has-text("Email")'):
            try:
                await page.locator(sel).first.click(timeout=6000)
                print("[klik]", sel)
                clicked = True
                break
            except Exception as e:
                print("[klik]", sel, "->", type(e).__name__)
        if not clicked:
            try:
                await page.locator(
                    'button:has-text("Continue with email")').first.click(
                        force=True, timeout=6000)
                print("[klik] force")
            except Exception as e:
                print("[klik] force ->", type(e).__name__)

        await page.wait_for_timeout(6000)
        await dump(page, "after")

        try:
            print("\n[email-inputs]",
                  await page.locator('input[type="email"]').count())
        except Exception as e:
            print("\n[email-inputs] blad", e)

        try:
            await ctx.close()
        except Exception:
            pass
        try:
            await pool.burn(lease)
        except Exception:
            pass
        return


if __name__ == "__main__":
    asyncio.run(main())
