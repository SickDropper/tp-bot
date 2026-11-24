# -*- coding: utf-8 -*-
import re
from pathlib import Path

NEW = '''async def signup(page, ident, code_task):
    email = page.locator('input[type="email"], input[name="email"]').first
    name = page.locator('input[name="name"], input[autocomplete="name"], '
                        'input[id*="name"]').first
    state = "none"
    for round_ in range(5):
        if page.is_closed():
            pages = page.context.pages
            page = pages[-1] if pages else await page.context.new_page()
        await page.goto("https://www.trustpilot.com/users/connect",
                        wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(2500)
        await dismiss_consent(page)
        banner = page.locator('button[data-country-banner-dismiss-button="true"]')
        if await banner.count():
            try:
                await banner.first.click(force=True)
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
        await page.wait_for_timeout(3000)
        await _snap(page, "06b-after-continue-" + str(round_))

        if page.is_closed():
            pages = page.context.pages
            page = pages[-1] if pages else await page.context.new_page()

        if "/users/connect" not in page.url:
            state = "logged"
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
    elif state != "logged":
        ids = await page.locator("input").evaluate_all(
            "els => els.map(e => e.id + '|' + e.name + '|' + e.type)")
        raise RuntimeError("rejestracja nie ruszyla; inputy: " + repr(ids))

    code_el = page.locator('#verification-code-input, input[inputmode="numeric"], '
                           'input[name="code"]')
    if await code_el.count():
        code = await code_task
        await code_el.first.fill(code)
        await page.wait_for_timeout(3000)
        await _snap(page, "07-after-code")

    return page


'''

p = Path("browser.py")
src = p.read_text(encoding="utf-8")
start = src.index("async def signup(")
m = re.search(r"\nasync def ", src[start + 10:])
end = start + 10 + m.start() + 1 if m else len(src)
p.write_text(src[:start] + NEW + src[end:], encoding="utf-8")
print("signup obsluguje przelogowanie")
