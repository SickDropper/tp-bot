# -*- coding: utf-8 -*-
from pathlib import Path

NEW = '''async def signup(page, ident, code_task):
    await page.goto("https://www.trustpilot.com/users/connect")
    await page.wait_for_timeout(2500)
    await dismiss_consent(page)

    await _click(page, [
        'button[name="reveal-email-flow"]',
        'button:has-text("Continue with email")',
    ])
    await page.wait_for_timeout(1200)
    await dismiss_consent(page)

    email = page.locator('input[type="email"], input[name="email"]').first
    await email.wait_for(state="visible", timeout=15000)
    for _ in range(3):
        await email.fill(ident["email"])
        if (await email.input_value()).strip() == ident["email"]:
            break
        await page.wait_for_timeout(500)

    name = page.locator('input[name="name"], input[autocomplete="name"], '
                        'input[id*="name"], input[type="text"]').first
    for attempt in range(3):
        await dismiss_consent(page)
        await _click(page, ['button[type="submit"]:has-text("Continue")',
                            'button:has-text("Continue")'])
        try:
            await name.wait_for(state="visible", timeout=8000)
            break
        except Exception:
            if attempt == 2:
                raise
            await page.wait_for_timeout(1500)

    await name.fill(ident["name"])
    await page.locator('input[type="checkbox"]:visible').first.check()
    await _click(page, ['button:has-text("Sign up")', 'button[type="submit"]'])
    await page.wait_for_timeout(3000)


'''

p = Path("browser.py")
src = p.read_text(encoding="utf-8")
start = src.index("async def signup(")
end = src.index("async def open_evaluate(")
p.write_text(src[:start] + NEW + src[end:], encoding="utf-8")
print("signup podmieniony")
