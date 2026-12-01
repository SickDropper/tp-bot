import asyncio
import datetime
import json
import os
import random

from patchright.async_api import async_playwright

import config, db, devices, fp_inject

_p = None
_major = None
_CTX = {}

CODE_SELECTORS = [
    '#verification-code-input',
    'input[name="verification-code-input"]',
    'input[autocomplete="one-time-code"]',
    'input[inputmode="numeric"]',
    'input[maxlength="1"]',
    'input[type="tel"]',
]


class Captcha(Exception):
    pass


class LeakError(Exception):
    pass


class WrongTarget(Exception):
    pass


async def playwright():
    global _p
    if _p is None:
        _p = await async_playwright().start()
    return _p


async def reset_playwright():
    global _p, _major
    stary = _p
    _p = None
    _major = None
    _CTX.clear()
    if stary is not None:
        try:
            await stary.stop()
        except Exception:
            pass


async def chrome_major():
    global _major
    if _major is None:
        p = await playwright()
        b = await p.chromium.launch(headless=True)
        _major = b.version.split(".")[0]
        await b.close()
    return _major


def accept(locale, lang):
    return locale + "," + lang + ";q=0.9,en;q=0.6"


def bare(domain):
    d = domain.lower().strip()
    if d.startswith("http"):
        d = d.split("//", 1)[1]
    d = d.split("/", 1)[0]
    return d[4:] if d.startswith("www.") else d


async def _snap(page, name):
    os.makedirs(config.DEBUG_DIR, exist_ok=True)
    try:
        await page.screenshot(path=config.DEBUG_DIR + "/" + name + ".png")
    except Exception:
        pass
    try:
        html = await page.content()
        with open(config.DEBUG_DIR + "/" + name + ".html", "w", encoding="utf-8") as f:
            f.write(html)
    except Exception:
        pass
    print("   [snap]", name, "->", page.url)


async def _page_text(page):
    try:
        t = await page.evaluate(
            "() => (document.body && document.body.innerText || '').slice(0, 400)")
        print("   [text]", " | ".join(t.split()))
    except Exception:
        pass


async def _goto(page, url, **kw):
    kw.setdefault("wait_until", "domcontentloaded")
    kw.setdefault("timeout", 60000)
    await page.goto(url, **kw)
    script = _CTX.get(id(page.context))
    if script:
        try:
            await page.evaluate(script)
        except Exception:
            pass


async def _resolve(page, selectors, timeout=15000):
    last = None
    for base in selectors:
        for sel in (base + ":visible", base):
            try:
                loc = page.locator(sel).first
                await loc.wait_for(state="visible", timeout=timeout)
                return loc
            except Exception as e:
                last = e
    raise last


async def _click(page, selectors, timeout=15000):
    loc = await _resolve(page, selectors, timeout)
    try:
        await loc.click(timeout=timeout)
    except Exception:
        await loc.click(force=True, timeout=timeout)


async def _fill(page, selectors, value, timeout=15000):
    loc = await _resolve(page, selectors, timeout)
    await loc.fill(value)


async def _wait_any(page, selectors, timeout=60000, step=500):
    elapsed = 0
    while elapsed < timeout:
        for sel in selectors:
            try:
                loc = page.locator(sel).first
                if await loc.is_visible():
                    return loc
            except Exception:
                pass
        await page.wait_for_timeout(step)
        elapsed += step
    return None


async def dismiss_consent(page):
    for sel in ('#onetrust-accept-btn-handler',
                'button:has-text("Accept all")',
                'button:has-text("Allow all")',
                'button:has-text("Akceptuj")',
                '.onetrust-close-btn-handler'):
        try:
            loc = page.locator(sel).first
            await loc.wait_for(state="visible", timeout=2500)
            await loc.click(timeout=3000)
            await page.wait_for_timeout(600)
            return
        except Exception:
            continue


async def enter_code(page, code):
    loc = page.locator('#verification-code-input').first
    await loc.wait_for(state="visible", timeout=20000)
    await loc.click()
    await loc.fill(code)
    await page.wait_for_timeout(500)
    await page.keyboard.press("Enter")


async def assert_target(page, target):
    want = bare(target["domain"])
    try:
        text = (await page.evaluate(
            "() => (document.body && document.body.innerText || '')")).lower()
    except Exception:
        text = ""
    url = page.url.lower()
    if want in text or want in url:
        return
    raise WrongTarget("strona nie potwierdza " + want + ", URL: " + page.url)


async def _launch(ident, lease):
    p = await playwright()
    dev = ident["device"]
    major = await chrome_major()
    ident["ua"] = devices.ua_for(dev, major)
    ch_ua = ('"Chromium";v="' + major + '", "Google Chrome";v="' + major +
             '", "Not?A_Brand";v="24"')

    ctx = await p.chromium.launch_persistent_context(
        user_data_dir=config.PROFILE_DIR + "/" + ident["id"],
        headless=False,
        proxy=lease.playwright(),
        user_agent=ident["ua"],
        locale=ident["locale"],
        timezone_id=ident["tz"],
        viewport={"width": ident["viewport"][0], "height": ident["viewport"][1]},
        screen={"width": dev["screen"][0], "height": dev["screen"][1]},
        device_scale_factor=dev["dpr"],
        is_mobile=dev["touch"] > 0,
        has_touch=dev["touch"] > 0,
        extra_http_headers={
            "Accept-Language": accept(ident["locale"], ident["lang"]),
            "sec-ch-ua": ch_ua,
            "sec-ch-ua-mobile": dev["mobile"],
            "sec-ch-ua-platform": dev["ch_platform"],
        },
        args=[
            "--lang=" + ident["locale"],
            "--use-angle=swiftshader",
            "--enable-unsafe-swiftshader",
            "--enable-gpu",
            "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
            "--disable-quic",
            "--disable-features=AsyncDns,DnsOverHttps,NetworkPrediction",
            "--dns-prefetch-disable",
            "--disable-blink-features=AutomationControlled",
        ],
    )

    script = fp_inject.INIT % {
        "device": json.dumps(dev),
        "canvas_seed": ident["canvas_seed"],
        "audio_seed": ident["audio_seed"],
    }
    _CTX[id(ctx)] = script
    await ctx.add_init_script(script)

    page = ctx.pages[0] if ctx.pages else await ctx.new_page()
    await page.add_init_script(script)

    obs = None
    for attempt in range(2):
        await _goto(page, "https://example.com")
        try:
            obs = await page.evaluate(fp_inject.PROBE)
            fp_inject.check(obs, ident)
            break
        except fp_inject.FpMismatch:
            if attempt == 1:
                await ctx.close()
                raise
            await page.wait_for_timeout(400)

    seen = await page.evaluate(
        "async () => (await (await fetch('https://api.ipify.org?format=json')).text())")
    if lease.ip not in seen:
        await ctx.close()
        raise LeakError("publiczne IP " + seen + " != " + lease.ip)

    ident["canvas_hash"] = obs["canvas"]
    if db.canvas_seen(obs["canvas"]):
        await ctx.close()
        raise fp_inject.FpMismatch("canvas powtorzony")
    return ctx


async def launch(ident, lease):
    try:
        return await _launch(ident, lease)
    except Exception as e:
        t = str(e)
        if ("Connection closed" not in t
                and "Target page, context or browser has been closed" not in t):
            raise
        print("   [drv] restart sterownika")
        await reset_playwright()
        return await _launch(ident, lease)


async def signup(page, ident, code_task):
    email = page.locator('input[type="email"], input[name="email"]').first
    name = page.locator('input[name="name"], input[autocomplete="name"], '
                        'input[id*="name"]').first
    code_sel = '#verification-code-input, input[inputmode="numeric"], input[name="code"]'
    state = "none"

    for round_ in range(5):
        if page.is_closed():
            pages = page.context.pages
            page = pages[-1] if pages else await page.context.new_page()
        await _goto(page, "https://www.trustpilot.com/users/connect")
        await page.wait_for_timeout(2500)
        await dismiss_consent(page)
        banner = page.locator('button[data-country-banner-dismiss-button="true"]')
        if await banner.count():
            try:
                await banner.first.click(force=True)
            except Exception:
                pass

        try:
            if await page.locator(code_sel).count():
                state = "code"
                break
        except Exception:
            pass

        try:
            await _click(page, ['button[name="reveal-email-flow"]',
                                'button:has-text("Continue with email")'])
        except Exception:
            await _snap(page, "05-no-reveal-" + str(round_))
            continue
        await page.wait_for_timeout(2000)
        await dismiss_consent(page)
        try:
            await email.wait_for(state="visible", timeout=12000)
        except Exception:
            await _snap(page, "05-no-email-" + str(round_))
            continue
        await email.fill(ident["email"])
        await page.wait_for_timeout(800)

        btn = page.locator('button[data-email-lookup-button="true"], '
                           'button[name="email-lookup"]').first
        try:
            await btn.evaluate("e => e.click()")
        except Exception:
            pass
        await page.wait_for_timeout(1200)
        await _snap(page, "06b-after-continue-" + str(round_))

        for _ in range(18):
            if page.is_closed():
                pages = page.context.pages
                page = pages[-1] if pages else await page.context.new_page()
            if "/users/connect" not in page.url:
                state = "logged"
                break
            try:
                if await name.count() and await name.first.is_visible():
                    state = "name"
                    break
            except Exception:
                pass
            await page.wait_for_timeout(1000)
        if state != "none":
            break

        try:
            await name.wait_for(state="visible", timeout=6000)
            state = "name"
            break
        except Exception:
            continue

    if state == "name":
        await name.fill(ident["name"])
        cb = page.locator('input[type="checkbox"]:visible')
        if await cb.count():
            await cb.first.check()
        await _click(page, ['button:has-text("Sign up")', 'button[type="submit"]'])
        await page.wait_for_timeout(2500)
        await _snap(page, "07-after-signup")
    elif state == "logged":
        pass
    elif state != "code":
        ids = await page.locator("input").evaluate_all(
            "els => els.map(e => e.id + '|' + e.name + '|' + e.type)")
        raise RuntimeError("rejestracja nie ruszyla; inputy: " + repr(ids))

    filled = False
    for attempt in range(4):
        deadline = asyncio.get_event_loop().time() + 120
        while asyncio.get_event_loop().time() < deadline and not filled:
            print('   [code]', attempt, code_task.done(),
                  await page.locator(code_sel).count(), page.url)
            if "/users/connect" not in page.url and "/evaluate/" not in page.url:
                filled = True
                break
            if code_task.done():
                code = code_task.result()
                try:
                    if await page.locator(code_sel).count():
                        await page.locator(code_sel).first.fill(code, timeout=6000)
                        await page.locator(code_sel).first.press("Enter")
                        filled = True
                except Exception:
                    pass
                if filled:
                    break
            await page.wait_for_timeout(2000)
        if filled:
            break

        await _goto(page, "https://www.trustpilot.com/users/connect")
        await page.wait_for_timeout(2500)
        await dismiss_consent(page)
        try:
            await _click(page, ['button[name="reveal-email-flow"]',
                                'button:has-text("Continue with email")'])
            await page.wait_for_timeout(1500)
            await email.fill(ident["email"])
            await page.wait_for_timeout(800)
            btn = page.locator('button[data-email-lookup-button="true"], '
                               'button[name="email-lookup"]').first
            await btn.evaluate("e => e.click()")
            await page.wait_for_timeout(4000)
            await _snap(page, "07b-code-retry-" + str(attempt))
        except Exception:
            pass

    if filled:
        await page.wait_for_timeout(3000)
        await _snap(page, "07-after-code")

    return page


async def open_evaluate(page, target):
    for attempt in range(3):
        try:
            await _goto(page, target["evaluate"])
            break
        except Exception:
            if attempt == 2:
                raise
            await page.wait_for_timeout(3000)
    await page.wait_for_timeout(2500)
    await dismiss_consent(page)


async def fill_review(page, stars, body):
    el = page.locator('[class*="star-rating"] button, [data-star-rating] button')
    if await el.count() >= stars:
        await el.nth(stars - 1).click()
    else:
        await page.locator('[aria-label*="' + str(stars) + '"]:visible').first.click()
    await page.wait_for_timeout(600)
    await _fill(page, ["textarea"], body["text"])
    await _fill(page, ['input[name="title"]', 'input[placeholder*="tytu"]',
                       'input[type="text"]'], body["title"])
    await _snap(page, "09-form-filled")

    d = (datetime.date.today()
         - datetime.timedelta(days=random.randint(1, 6))).isoformat()
    el = page.locator('input[data-date-of-experience-input="true"], '
                      '#review-date-of-experience')
    if await el.count():
        await el.first.fill(d)
        await el.first.dispatch_event("change")
    await page.wait_for_timeout(500)


async def submit(page):
    await dismiss_consent(page)
    await page.wait_for_timeout(1200)

    cb = page.locator('input[data-testid="incentivised-checkbox"]:visible, '
                      'form input[type="checkbox"]:visible')
    if await cb.count() and random.random() < 0.5:
        try:
            await cb.first.check()
        except Exception:
            await cb.first.click(force=True)
        await page.wait_for_timeout(600)

    await page.keyboard.press("End")
    await page.wait_for_timeout(1000)

    sels = ['button[data-submit-review-button="true"]',
            'button:has-text("Wyślij")', 'button:has-text("Opublikuj")',
            'button:has-text("Submit")', 'button[type="submit"]',
            'div[role="button"]:has-text("Wyślij")']
    btn = None
    for _ in range(12):
        for sel in sels:
            loc = page.locator(sel)
            for i in range(await loc.count()):
                if await loc.nth(i).is_visible():
                    btn = loc.nth(i)
                    break
            if btn is not None:
                break
        if btn is not None:
            break
        await page.wait_for_timeout(2000)

    if btn is None:
        texts = await page.locator("button, div[role='button']").all_inner_texts()
        raise RuntimeError("brak przycisku submit; kontrolki: " + repr(texts[-25:]))

    await btn.scroll_into_view_if_needed()
    await page.wait_for_timeout(400)
    await btn.click(force=True)

    for _ in range(30):
        await page.wait_for_timeout(2000)
        if "/evaluate/" not in page.url:
            break
        try:
            if not await page.locator('[data-submit-review-button="true"]').first.is_disabled():
                break
        except Exception:
            break
    await page.wait_for_timeout(10000)
    await _snap(page, "10-submitted")

    frames = page.locator("iframe[src*='recaptcha']")
    for i in range(await frames.count()):
        box = await frames.nth(i).bounding_box()
        if box and box["height"] > 60 and box["width"] > 100:
            raise Captcha("captcha")

    if "/evaluate/" in page.url:
        raise RuntimeError("submit nie przeszedl, URL: " + page.url)

    href = await page.evaluate("""() => {
        const a = [...document.querySelectorAll('a[href*="/reviews/"]')];
        return a.length ? a[0].href : "";
    }""")
    return href or page.url
