# -*- coding: utf-8 -*-
from pathlib import Path

NEW = '''    email = page.locator('input[type="email"], input[name="email"]').first
    await email.wait_for(state="visible", timeout=15000)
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
        await _click(page, ['button[type="submit"]:has-text("Continue")',
                            'button:has-text("Continue")'])
        await page.wait_for_timeout(1500)
        await _snap(page, "06b-after-continue-" + str(attempt))
        try:
            await name.wait_for(state="visible", timeout=8000)
            break
        except Exception:
            if attempt == 2:
                raise

'''

p = Path("browser.py")
src = p.read_text(encoding="utf-8")
start = src.index('    email = page.locator(')
end = src.index('    await name.fill(ident["name"])')
p.write_text(src[:start] + NEW + src[end:], encoding="utf-8")
print("zrzuty dodane")
