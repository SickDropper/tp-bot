# -*- coding: utf-8 -*-
import re
from pathlib import Path

NEW = '''async def signup(page, ident, code_task):
    email = page.locator('input[type="email"], input[name="email"]').first
    name = page.locator('input[name="name"], input[autocomplete="name"], '
                        'input[id*="name"]').first
    ok = False
    for round_ in range(5):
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
        await page.wait_for_timeout(1000)

        btn = page.locator('button[data-email-lookup-button="true"], '
                           'button[name="email-lookup"]').first
        try:
            await btn.evaluate("e => e.click()")
        except Exception:
            await email.press("Enter")
        await page.wait_for_timeout(2500)
        await _snap(page, "06b-after-continue-" + str(round_))

        try:
            await name.wait_for(state="visible", timeout=8000)
            ok = True
            break
        except Exception:
            await email.press("Enter")
            await page.wait_for_timeout(2000)
            try:
                await name.wait_for(state="visible", timeout=6000)
                ok = True
                break
            except Exception:
                continue

    if not ok:
        ids = await page.locator("input").evaluate_all(
            "els => els.map(e => e.id + '|' + e.name + '|' + e.type)")
        raise RuntimeError("brak pola imienia; inputy: " + repr(ids))

    await name.fill(ident["name"])
    await page.locator('input[type="checkbox"]:visible').first.check()
    await _click(page, ['button:has-text("Sign up")', 'button[type="submit"]'])
    await page.wait_for_timeout(2000)
    await _snap(page, "07-after-signup")

    code = await code_task
    await _fill(page, ['#verification-code-input', 'input[inputmode="numeric"]',
                       'input[name="code"]'], code)
    await page.wait_for_timeout(3000)
    await _snap(page, "07-after-code")

    if "/users/connect" in page.url:
        raise RuntimeError("kod nie zostal przyjety, URL: " + page.url)


'''

p = Path("browser.py")
src = p.read_text(encoding="utf-8")
start = src.index("async def signup(")
m = re.search(r"\nasync def ", src[start + 10:])
end = start + 10 + m.start() + 1 if m else len(src)
p.write_text(src[:start] + NEW + src[end:], encoding="utf-8")
print("signup w petli")
