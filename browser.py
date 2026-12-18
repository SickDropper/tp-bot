import asyncio
import datetime
import json
import os
import random

from patchright.async_api import async_playwright

import config
import db
import devices
import fp_inject
from mailbox import MailTimeout

_p = None
_major = None

import sys as _sys

if _sys.platform == "win32":
    import asyncio as _aio
    import ctypes as _ct

    try:
        _ct.windll.winmm.timeBeginPeriod(1)
    except Exception:
        pass

    class _LatchPolicy(_aio.DefaultEventLoopPolicy):
        """loop.time() nie moze sie cofac - inaczej assert w win/core.c."""

        def new_event_loop(self):
            loop = super().new_event_loop()
            orig = loop.time
            stan = [orig()]

            def czas():
                v = orig()
                if v < stan[0]:
                    v = stan[0]
                stan[0] = v
                return v

            loop.time = czas
            return loop

    _aio.set_event_loop_policy(_LatchPolicy())

CODE_SELECTORS = [
    "#verification-code-input",
    'input[name="verification-code-input"]',
    'input[autocomplete="one-time-code"]',
    'input[inputmode="numeric"]',
    'input[maxlength="1"]',
    'input[type="tel"]',
    'input[placeholder*="code" i]',
    'input[placeholder*="kod" i]',
]
CODE_SEL = ", ".join(CODE_SELECTORS)

EMAIL_SEL = "#signup-email-input, #email-lookup"

JS_STAN = """() => {
    if (document.querySelector('#verification-code-input, '
        + 'input[autocomplete="one-time-code"], '
        + 'input[placeholder*="code" i], input[placeholder*="kod" i]'))
        return 'kod';
    if (document.querySelector('#signup-name-input')) return 'imie';
    if (document.querySelector('button[name="email-lookup"]')) return 'dalej';
    return '';
}"""

JS_DALEJ = """() => {
    const b = document.querySelector('button[name="email-lookup"]');
    if (b) b.click();
}"""

KOD_PROBY = 1
KOD_SEK = 90

_SCRIPTS = {}


class Captcha(Exception):
    pass


class LeakError(Exception):
    pass


class WrongTarget(Exception):
    pass


class DriverDead(Exception):
    pass


async def playwright():
    global _p
    if _p is None:
        _p = await async_playwright().start()
    return _p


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


def _bind(page, script):
    if not script:
        return
    _SCRIPTS[id(page)] = script


async def _retouch(page):
    s = _SCRIPTS.get(id(page))
    if not s:
        return
    try:
        await page.evaluate(s)
    except Exception:
        pass


async def _goto(page, url, **kw):
    await page.goto(url, **kw)
    await _retouch(page)


async def _snap(page, name):
    os.makedirs(config.DEBUG_DIR, exist_ok=True)
    try:
        await page.screenshot(path=config.DEBUG_DIR + "/" + name + ".png")
    except Exception:
        pass
    try:
        html = await page.content()
        with open(config.DEBUG_DIR + "/" + name + ".html", "w",
                  encoding="utf-8") as f:
            f.write(html)
    except Exception:
        pass


async def _describe(page):
    try:
        data = await page.evaluate("""() => {
            const ins = [...document.querySelectorAll('input')].map(e => ({
                type: e.type, name: e.name, id: e.id, ph: e.placeholder,
                val: (e.value || '').length,
                vis: !!(e.offsetWidth || e.offsetHeight)}));
            const bs = [...document.querySelectorAll('button, [role="button"]')]
                .map(e => (e.innerText || '').trim()).filter(t => t).slice(0, 25);
            return {ins, bs, url: location.href};
        }""")
        print("   [inputs]", data["ins"])
        print("   [buttons]", data["bs"])
    except Exception as e:
        print("   [describe]", e)


async def _signup_btns(page):
    try:
        info = await page.evaluate("""() => {
            return [...document.querySelectorAll('button, a, [role="button"]')]
              .filter(e => /sign\\s*up/i.test(e.innerText || ''))
              .map(e => ({tag: e.tagName.toLowerCase(), name: e.name || '',
                          type: e.type || '', dis: !!e.disabled,
                          href: e.getAttribute('href') || '',
                          txt: (e.innerText || '').trim().slice(0, 30),
                          vis: !!(e.offsetWidth || e.offsetHeight)}));
        }""")
        print("   [signup-btns]", info)
    except Exception as e:
        print("   [signup-btns]", e)


async def _page_text(page):
    try:
        t = await page.evaluate(
            "() => (document.body && document.body.innerText || '').slice(0, 300)")
        print("   [text]", " | ".join(t.split()))
    except Exception:
        pass


async def _zyje(page):
    for _ in range(3):
        try:
            await page.evaluate("1")
            return
        except Exception as e:
            msg = str(e)
            if ("Execution context was destroyed" in msg
                    or "navigat" in msg.lower()):
                await page.wait_for_timeout(1500)
                continue
            raise DriverDead("driver padl: " + msg[:120])
    raise DriverDead("strona nie odpowiada")


async def _resolve(page, selectors, timeout=15000):
    last = None
    for sel in selectors:
        loc = page.locator(sel).first
        try:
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


async def _widoczny(page, sel):
    try:
        loc = page.locator(sel).first
        return bool(await loc.count()) and await loc.is_visible()
    except Exception:
        return False


async def dismiss_consent(page):
    """Zamyka baner zgód. 'Manage cookies' otwiera panel, wiec go domyka."""
    for sel in ("#onetrust-accept-btn-handler",
                'button:has-text("Accept all")',
                'button:has-text("Accept All")',
                'button:has-text("Akceptuj wszystkie")',
                'button:has-text("Zaakceptuj wszystkie")',
                'button:has-text("Allow all")'):
        if await _widoczny(page, sel):
            try:
                await page.locator(sel).first.click(timeout=2500)
                await page.wait_for_timeout(800)
                return True
            except Exception:
                continue
    if await _widoczny(page, 'button:has-text("Manage cookies")'):
        try:
            await page.locator('button:has-text("Manage cookies")').first.click(timeout=2500)
            await page.wait_for_timeout(1200)
            for sel in ("#onetrust-accept-btn-handler",
                        'button:has-text("Confirm my choices")',
                        'button:has-text("Potwierdź moje wybory")',
                        'button:has-text("Accept all")',
                        "#close-pc-btn-handler"):
                if await _widoczny(page, sel):
                    await page.locator(sel).first.click(timeout=2500)
                    await page.wait_for_timeout(800)
                    return True
        except Exception:
            pass
    return False


async def assert_target(page, target):
    want = bare(target["domain"])
    if not want:
        return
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
    ident["ua"] = ("Mozilla/5.0 (" + dev["ua_plat"] + ") AppleWebKit/537.36"
                   " (KHTML, like Gecko) Chrome/" + major +
                   ".0.0.0 Safari/537.36")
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
            "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
            "--disable-quic",
            "--disable-features=AsyncDns,DnsOverHttps,NetworkPrediction",
            "--dns-prefetch-disable",
            "--disable-blink-features=AutomationControlled",
            "--disk-cache-size=1",
            "--media-cache-size=1",
            "--disable-gpu-shader-disk-cache",
        ],
    )

    script = fp_inject.INIT % {
        "device": json.dumps(dev),
        "canvas_seed": ident["canvas_seed"],
        "audio_seed": ident["audio_seed"],
        "major": '"' + major + '"',
        "languages": json.dumps([ident["locale"], ident["lang"], "en"]),
    }
    try:
        await ctx.add_init_script(script)
    except Exception:
        pass

    page = ctx.pages[0] if ctx.pages else await ctx.new_page()
    _bind(page, script)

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
    ip_pub = ""
    try:
        ip_pub = json.loads(seen).get("ip", "")
    except Exception:
        pass
    if not ip_pub:
        if lease.ip not in seen:
            await ctx.close()
            raise LeakError("publiczne IP " + seen + " != " + lease.ip)
    elif ip_pub != lease.ip:
        stare = lease.ip
        lease.ip = ip_pub
        if not db.ip_seen(ip_pub):
            db.bind(ip_pub, lease.cc, lease.asn, ident["id"],
                    lease.country_actual)
        db.set_state(stare, "drift")
        print("   [ip] korekta", stare, "->", ip_pub)

    ident["canvas_hash"] = obs["canvas"]
    if db.canvas_seen(obs["canvas"], ident["id"]):
        await ctx.close()
        raise fp_inject.FpMismatch("canvas powtorzony")
    return ctx


async def warmup(page, target):
    prof = target.get("profile") or ""
    if prof:
        try:
            await _goto(page, prof, wait_until="domcontentloaded", timeout=45000)
            await page.wait_for_timeout(random.randint(1800, 3600))
            for _ in range(random.randint(2, 4)):
                await page.mouse.wheel(0, random.randint(350, 900))
                await page.wait_for_timeout(random.randint(900, 2200))
            karty = page.locator('article a[href*="/reviews/"]')
            for i in range(min(await karty.count(), random.randint(*config.READ_REVIEWS))):
                try:
                    await karty.nth(i).click(timeout=6000)
                    await page.wait_for_timeout(random.randint(2500, 6000))
                    for _ in range(random.randint(1, 3)):
                        await page.mouse.wheel(0, random.randint(300, 800))
                        await page.wait_for_timeout(random.randint(700, 1800))
                    await page.go_back(wait_until="domcontentloaded", timeout=30000)
                    await page.wait_for_timeout(random.randint(900, 2000))
                except Exception:
                    break
            if random.random() < 0.45:
                try:
                    await page.mouse.wheel(0, 2400)
                    await page.wait_for_timeout(1200)
                except Exception:
                    pass
        except Exception:
            pass
    await page.wait_for_timeout(random.randint(20000, 45000))


async def _wpisz(page, sel, tekst):
    try:
        await page.evaluate("""(s) => {
            const e = document.querySelector(s);
            if (!e) return;
            e.focus();
            try { e.select(); } catch (x) {}
        }""", sel)
    except Exception:
        pass
    try:
        await page.keyboard.type(tekst, delay=random.randint(*config.TYPING_DELAY))
    except Exception:
        pass


async def _blur(page, sel):
    try:
        await page.evaluate("""(s) => {
            const e = document.querySelector(s);
            if (e) e.blur();
        }""", sel)
    except Exception:
        pass


async def _pola(page):
    try:
        return await page.evaluate("""() => ({
            e: (document.querySelector('#signup-email-input, #email-lookup')
                || {}).value || '',
            n: (document.querySelector('#signup-name-input') || {}).value || ''
        })""")
    except Exception:
        return {"e": "", "n": ""}


async def _po_kodzie(page, name, ident):
    try:
        if await name.count() and await name.first.is_visible():
            await name.fill(ident["name"])
            cb = page.locator('input[type="checkbox"]:visible')
            if await cb.count():
                await cb.first.check()
            await _click(page, ['button[name="signup"]',
                                'button[type="submit"]'])
            await page.wait_for_timeout(2500)
            await _snap(page, "07-name-po-kodzie")
    except Exception:
        pass


async def _wyslij_signup(page):
    js = """() => {
        const c = [...document.querySelectorAll('button')]
          .filter(e => /^\\s*sign\\s*up\\s*$/i.test(e.innerText || ''))
          .filter(e => !e.disabled && (e.offsetWidth || e.offsetHeight));
        if (!c.length) return false;
        c[c.length - 1].click();
        return true;
    }"""
    for _ in range(15):
        try:
            if await page.evaluate(js):
                return True
        except Exception:
            pass
        await page.wait_for_timeout(1000)
    return False


async def _klik_js(page, wzor):
    """Klika ostatni widoczny przycisk pasujacy do wyrazenia."""
    try:
        return await page.evaluate("""(w) => {
            const re = new RegExp(w, "i");
            const b = [...document.querySelectorAll('button, [role="button"]')]
              .filter(e => re.test(e.innerText || ''))
              .filter(e => e.offsetWidth || e.offsetHeight);
            if (!b.length) return false;
            b[b.length - 1].click();
            return true;
        }""", wzor)
    except Exception:
        return False


async def _formularz_email(page, ident):
    """Doprowadza do pola e-mail, niezaleznie od tego, gdzie rzuci strona."""
    kraj = ident["locale"].split("-")[-1].lower()
    etykieta = KRAJ_LABEL.get(kraj)
    for proba in range(8):
        if await page.locator(EMAIL_SEL).count():
            return True
        if await page.locator(CODE_SEL).count():
            return True

        zrobione = False
        if etykieta and proba < 2:
            if await _widoczny(page, 'button:has-text("' + etykieta + '")'):
                try:
                    await page.locator('button:has-text("' + etykieta + '")').last \
                        .click(force=True, timeout=3000)
                    print("   [kraj]", etykieta)
                    zrobione = True
                except Exception:
                    pass

        if not zrobione:
            for sel in ('button:has-text("Continue with email")',
                        'a:has-text("Continue with email")',
                        '[role="button"]:has-text("Continue with email")'):
                if await _widoczny(page, sel):
                    try:
                        await page.locator(sel).first.click(force=True,
                                                            timeout=4000)
                        print("   [form] continue with email (klik)")
                        print("   [form] url po kliku:", page.url)
                        zrobione = True
                        break
                    except Exception:
                        pass

        if not zrobione:
            for wzor, opis in (("continue with email", "form"),
                               ("^\\s*log\\s*in\\s*$", "nav"),
                               ("^\\s*sign\\s*up\\s*$", "nav")):
                if await _klik_js(page, wzor):
                    print("   [" + opis + "]", wzor)
                    zrobione = True
                    break

        if not zrobione:
            for sel in ('a[href*="/users/connect"]', 'a[href*="/login"]',
                        'button:has-text("Log in")', 'a:has-text("Log in")'):
                if await _widoczny(page, sel):
                    try:
                        await page.locator(sel).first.click(force=True, timeout=4000)
                        print("   [nav] log in")
                        zrobione = True
                        break
                    except Exception:
                        pass

        for _ in range(8):
            await page.wait_for_timeout(1000)
            if await page.locator(EMAIL_SEL).count():
                return True
            if await page.locator(CODE_SEL).count():
                return True
    return await page.locator(EMAIL_SEL).count() > 0


async def _wpisz_kod(page, code):
    """Wpisuje kod i wysyla. True, gdy ekran kodu zniknal."""
    await _click(page, [CODE_SEL])
    await page.keyboard.type(code, delay=90)
    await page.wait_for_timeout(500)

    przycisk = None
    for sel in ('button[type="submit"]', 'button[name="login"]',
                'button:has-text("Log in")', 'button:has-text("Zaloguj")',
                'button:has-text("Continue")'):
        if await _widoczny(page, sel):
            przycisk = page.locator(sel).last
            break
    if przycisk is not None:
        await przycisk.click(force=True)
    else:
        await page.keyboard.press("Enter")

    for _ in range(15):
        await page.wait_for_timeout(1000)
        if "users/connect" not in page.url:
            return True
        try:
            if not await page.locator(CODE_SEL).count():
                return True
        except Exception:
            return True
    return False


async def signup(page, ident, code_task):
    email = page.locator(EMAIL_SEL).first
    name = page.locator('#signup-name-input, input[name="name"], '
                        'input[autocomplete="name"]').first
    state = "none"
    connect = ("https://www.trustpilot.com/users/connect?locale="
               + ident["locale"])

    for round_ in range(5):
        if page.is_closed():
            pages = page.context.pages
            stara = id(page)
            page = pages[-1] if pages else await page.context.new_page()
            _bind(page, _SCRIPTS.get(stara, ""))

        await _zyje(page)

        try:
            await _goto(page, connect, wait_until="domcontentloaded",
                        timeout=90000)
        except Exception:
            continue
        await page.wait_for_timeout(3000)
        await dismiss_consent(page)

        if "signup.business" in page.url:
            await _snap(page, "05b-business-" + str(round_))
            continue

        for sel in ('button[data-country-banner-dismiss-button="true"]',
                    'button[aria-label="Dismiss"]'):
            try:
                loc = page.locator(sel).first
                if await loc.count():
                    await loc.click(force=True, timeout=2000)
                    await page.wait_for_timeout(400)
                    break
            except Exception:
                pass

        if not await page.locator(EMAIL_SEL).count():
            await _formularz_email(page, ident)

        if "end-of-the-line" in page.url:
            await _snap(page, "07-end-of-line-" + str(round_))
            raise Captcha("end-of-the-line")

        if await page.locator(CODE_SEL).count():
            state = "code"

        if state != "code":
            if not await page.evaluate(
                    "() => !!document.querySelector('#signup-email-input, "
                    "#email-lookup')"):
                await _describe(page)
                await _page_text(page)
                await _snap(page, "05-no-email-" + str(round_))
                continue

            await _wpisz(page, EMAIL_SEL, ident["email"])
            await page.wait_for_timeout(300)
            await _blur(page, EMAIL_SEL)

            cel = ""
            for _krok in range(3):
                cel = ""
                for _ in range(16):
                    cel = await page.evaluate(JS_STAN)
                    if cel in ("imie", "kod"):
                        break
                    await page.wait_for_timeout(500)
                if cel in ("imie", "kod"):
                    break
                if cel == "dalej":
                    try:
                        await page.evaluate(JS_DALEJ)
                        print("   [wyslij] continue with email")
                    except Exception:
                        pass
                    await page.wait_for_timeout(1500)
                else:
                    break

            if cel == "imie":
                await _wpisz(page, "#signup-name-input", ident["name"])
                await page.wait_for_timeout(200)
                await _blur(page, "#signup-name-input")
                if not (await _pola(page))["n"]:
                    await _wpisz(page, "#signup-name-input", ident["name"])
                    await _blur(page, "#signup-name-input")

            await page.wait_for_timeout(800)

            stan = await _pola(page)
            print("   [pola] email", len(stan["e"]), "name", len(stan["n"]),
                  "cel", cel or "brak")

            if cel == "kod":
                state = "code"
            else:
                if not stan["e"]:
                    await _snap(page, "05-puste-pola-" + str(round_))
                    await _describe(page)
                    continue

                wyslane = await _wyslij_signup(page)
                if wyslane:
                    print("   [wyslij] js sign up")
                else:
                    print("   [wyslij] brak przycisku signup")
                    try:
                        await email.press("Enter")
                        await page.wait_for_timeout(800)
                        wyslane = "users/connect" not in page.url
                        print("   [wyslij] enter w polu e-mail")
                    except Exception:
                        pass

                await page.wait_for_timeout(1500)
                await _snap(page, "06b-after-continue-" + str(round_))

                if "signup.business" in page.url:
                    await _signup_btns(page)
                    continue

                if not wyslane:
                    await _signup_btns(page)
                    await _describe(page)
                    continue

                if await _wait_any(page, CODE_SELECTORS,
                                   timeout=25000) is not None:
                    state = "code"
                else:
                    await _snap(page, "06c-brak-kodu-" + str(round_))
                    await _page_text(page)

        if state != "code":
            continue

        for _ in range(KOD_PROBY):
            if code_task.done():
                try:
                    code = code_task.result()
                except Exception:
                    code = None
            else:
                for _ in range(KOD_SEK):
                    if code_task.done():
                        break
                    await page.wait_for_timeout(1000)
                if code_task.done():
                    try:
                        code = code_task.result()
                    except Exception:
                        code = None
                else:
                    code = None
            if not code:
                break
            print("   [code]", code)
            try:
                przyjety = await _wpisz_kod(page, code)
            except Exception as e:
                print("   [code] wpisanie padlo", type(e).__name__, str(e)[:80])
                przyjety = False
            if przyjety:
                await _po_kodzie(page, name, ident)
                state = "logged"
                break
            await _page_text(page)
            await _snap(page, "06d-kod-odrzucony")
        if state == "logged":
            break

    if state != "logged":
        if code_task.done():
            try:
                code_task.exception()
            except Exception:
                pass
        await _snap(page, "07-fail")
        raise RuntimeError("signup nieudany, URL: " + page.url)
    await _snap(page, "08-signed")
    return page


async def stan_konta(page, ident):
    """True = sesja zyje. False = wylogowany (connect nie przekierowal)."""
    try:
        await _goto(page, "https://www.trustpilot.com/users/connect?locale="
                    + ident["locale"], wait_until="domcontentloaded",
                    timeout=60000)
    except Exception:
        return False
    await page.wait_for_timeout(2500)
    return "users/connect" not in page.url


async def open_evaluate(page, target):
    url = "https://www.trustpilot.com/evaluate/" + bare(target["domain"])
    for attempt in range(3):
        try:
            await _goto(page, url, wait_until="domcontentloaded",
                        timeout=60000)
            break
        except Exception:
            if attempt == 2:
                raise
            await page.wait_for_timeout(3000)
    await page.wait_for_timeout(2500)
    await dismiss_consent(page)


OSWIADCZENIE = "Przesyłając tę recenzję"

KRAJ_LABEL = {"pl": "Polska", "de": "Deutschland", "at": "Österreich",
              "pt": "Portugal", "es": "España", "nl": "Nederland",
              "cz": "Česko", "sv": "Sverige", "it": "Italia",
              "fr": "France", "gb": "United Kingdom", "ie": "Ireland",
              "gr": "Ελλάδα", "si": "Slovenija", "bg": "България",
              "dk": "Danmark", "ee": "Eesti", "hr": "Hrvatska",
              "hu": "Magyarország", "lt": "Lietuva", "lu": "Luxembourg",
              "lv": "Latvija", "mt": "Malta", "ro": "România",
              "sk": "Slovensko", "be": "België"}


async def _zaznacz(loc, label=None):
    """Klika checkbox i weryfikuje stan. True, gdy zaznaczony."""
    if loc is None:
        return False
    try:
        if await loc.is_checked():
            return True
    except Exception:
        pass
    proby = [
        lambda: loc.check(timeout=3000),
        lambda: loc.click(force=True, timeout=3000),
        lambda: (label.click(timeout=3000) if label is not None
                 else asyncio.sleep(0)),
        lambda: loc.evaluate("e => e.click()"),
    ]
    for akcja in proby:
        try:
            await akcja()
        except Exception:
            pass
        await asyncio.sleep(0.25)
        try:
            if await loc.is_checked():
                return True
        except Exception:
            pass
    return False


async def _oswiadczenie(page):
    """Locator (input, label) obowiązkowego potwierdzenia nad przyciskiem."""
    try:
        lab = page.locator('label:has-text("' + OSWIADCZENIE + '")').first
        if await lab.count():
            inp = lab.locator('input[type="checkbox"]')
            if await inp.count():
                return inp.first, lab
            return None, lab
    except Exception:
        pass
    boxes = page.locator('form input[type="checkbox"]')
    n = await boxes.count()
    if n:
        return boxes.nth(n - 1), None
    return None, None


async def fill_review(page, stars, body, days_back=2, incentive=False):
    el = page.locator('[class*="star-rating"] button, [data-star-rating] button')
    if await el.count() >= stars:
        gwiazda = el.nth(stars - 1)
    else:
        gwiazda = page.locator('[aria-label*="' + str(stars) + '"]:visible').first
    try:
        await gwiazda.click(timeout=6000)
    except Exception:
        try:
            await gwiazda.check(force=True, timeout=4000)
        except Exception:
            await gwiazda.evaluate("e => e.click()")
    await page.wait_for_timeout(random.randint(700, 1600))

    if await _wait_any(page, ["textarea"], timeout=15000) is None:
        await _page_text(page)
        raise RuntimeError("brak pola tekstowego po wyborze gwiazdek")

    await _wpisz(page, "textarea", body["text"])
    try:
        if not await page.locator("textarea").first.input_value():
            await _fill(page, ["textarea"], body["text"])
    except Exception:
        pass
    await page.wait_for_timeout(random.randint(900, 2400))
    await _wpisz(page, 'input[name="title"], input[placeholder*="tytu"],'
                      ' input[type="text"]', body["title"])
    await page.wait_for_timeout(random.randint(*config.TYPING_DELAY) * 4)

    d = (datetime.date.today() - datetime.timedelta(days=days_back)).isoformat()
    el = page.locator('input[data-date-of-experience-input="true"], '
                      '#review-date-of-experience')
    if await el.count():
        await el.first.fill(d)
        await el.first.dispatch_event("change")
    await page.wait_for_timeout(500)

    if incentive:
        loc = page.locator('input[data-testid="incentivised-checkbox"]').first
        try:
            if await loc.count():
                await _zaznacz(loc)
        except Exception:
            pass

    await _snap(page, "09-form-filled")

    inp, lab = await _oswiadczenie(page)
    if not await _zaznacz(inp, lab):
        await _snap(page, "09a-brak-oswiadczenia")
        raise RuntimeError("nie zaznaczono oswiadczenia")
    await _snap(page, "09b-oswiadczenie")


async def _review_link(page, znane=()):
    """Pierwszy link do opinii, ktorego nie ma jeszcze w bazie."""
    try:
        links = await page.evaluate("""() => {
            return [...document.querySelectorAll('a[href*="/reviews/"]')]
                   .map(a => a.href);
        }""")
    except Exception:
        return ""
    if not links:
        return ""
    znane = set(znane or ())
    for h in links:
        if h not in znane:
            return h
    return links[0]


async def _big_recaptcha(page):
    frames = page.locator("iframe[src*='recaptcha']")
    for i in range(await frames.count()):
        try:
            box = await frames.nth(i).bounding_box()
        except Exception:
            continue
        if box and box["height"] > 120 and box["width"] > 200:
            return True
    return False


async def submit(page, znane=()):
    await dismiss_consent(page)
    await page.wait_for_timeout(random.randint(2000, 5000))
    for _ in range(random.randint(1, 3)):
        await page.mouse.wheel(0, -random.randint(200, 600))
        await page.wait_for_timeout(random.randint(600, 1500))
    await page.mouse.wheel(0, 900)
    await page.wait_for_timeout(random.randint(800, 2000))

    inp, lab = await _oswiadczenie(page)
    if inp is not None and not await _zaznacz(inp, lab):
        raise RuntimeError("oswiadczenie odznaczone przed wysylka")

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
    await page.wait_for_timeout(2000)
    await _snap(page, "10-submitted")

    if "/evaluate/" in page.url:
        try:
            inp, lab = await _oswiadczenie(page)
            if inp is not None and not await inp.is_checked():
                await _zaznacz(inp, lab)
                await page.wait_for_timeout(600)
                await btn.click(force=True)
                for _ in range(15):
                    await page.wait_for_timeout(2000)
                    if "/evaluate/" not in page.url:
                        break
                await page.wait_for_timeout(1500)
                await _snap(page, "10b-submitted-retry")
        except Exception:
            pass

    href = await _review_link(page, znane)

    try:
        tresc = (await page.evaluate(
            "() => document.body.innerText.slice(0, 1200)")).lower()
    except Exception:
        tresc = ""
    if any(k in tresc for k in ("oczekuje", "pending", "moderacj", "sprawdz")):
        await _snap(page, "10c-pending")

    if "/evaluate/" in page.url:
        if await _big_recaptcha(page):
            raise Captcha("captcha")
        raise RuntimeError("submit nie przeszedl, URL: " + page.url)

    for _ in range(12):
        await page.wait_for_timeout(3000)
        href = await _review_link(page, znane) or href
        try:
            if await page.get_by_text("Dziękujemy").count() and href:
                break
        except Exception:
            pass
    await page.wait_for_timeout(6000)
    await _snap(page, "11-settled")

    return href or page.url


CACHE = ("Default/Cache", "Default/Code Cache", "Default/GPUCache",
         "Default/DawnCache", "Default/DawnGraphiteCache",
         "Default/DawnWebGPUCache", "Default/Media Cache",
         "Default/Service Worker/CacheStorage",
         "Default/Service Worker/ScriptCache",
         "ShaderCache", "GrShaderCache", "GraphiteDawnCache")


def trim(profil):
    import shutil
    for wzg in CACHE:
        shutil.rmtree(os.path.join(profil, wzg), ignore_errors=True)


async def shutdown():
    global _p, _major
    if _p is not None:
        try:
            await _p.stop()
        except Exception:
            pass
    _p = None
    _major = None


def reset_driver():
    global _p, _major
    _p = None
    _major = None


async def launch(ident, lease):
    """Uruchamia kontekst, po smierci sterownika podnosi go jeszcze raz."""
    for proba in range(2):
        try:
            return await _launch(ident, lease)
        except Exception as e:
            tekst = str(e)
            trup = ("Connection closed" in tekst or "Target closed" in tekst
                    or "socket.send() raised exception" in tekst)
            if proba == 1 or not trup:
                raise
            print("   [driver] restart po:", tekst[:90])
            reset_driver()
            await asyncio.sleep(3)
