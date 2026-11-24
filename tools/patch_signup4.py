# -*- coding: utf-8 -*-
import re
from pathlib import Path

NEW = '''async def signup(page, ident, code_task):
    email = page.locator('input[type="email"], input[name="email"]').first
    for round_ in range(3):
        await page.goto("https://www.trustpilot.com/users/connect",
                        wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(2500)
        await dismiss_consent(page)
        await _click(page, ['button[name="reveal-email-flow"]',
                            'button:has-text("Continue with email")'])
        await page.wait_for_timeout(1500)
        await dismiss_consent(page)
        try:
            await email.wait_for(state="visible", timeout=12000)
            break
        except Exception:
            await _snap(page, "05-no-email-" + str(round_))
            if round_ == 2:
                raise

    for _ in range(3):
        await email.fill(ident["email"])
        if (await email.input_value()).strip() == ident["email"]:
            break
        await page.wait_for_timeout(500)
    await _snap(page, "06-email")

    name = page.locator('input[name="name"], input[autocomplete="name"], '
                        'input[id*="name"], input[type="text"]').first
    for attempt in range(3):
        await dismiss_consent(page)
        btn = page.locator('button[data-email-lookup-button="true"], '
                           'button[name="email-lookup"]').first
        await btn.click(force=True)
        await page.wait_for_timeout(2500)
        await _snap(page, "06b-after-continue-" + str(attempt))
        try:
            await name.wait_for(state="visible", timeout=9000)
            break
        except Exception:
            if attempt == 2:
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
print("signup odbudowany")
