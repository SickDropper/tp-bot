# -*- coding: utf-8 -*-
import re
from pathlib import Path

NEW = '''    code_sel = '#verification-code-input, input[inputmode="numeric"], input[name="code"]'
    filled = False
    for attempt in range(4):
        deadline = asyncio.get_event_loop().time() + 120
        while asyncio.get_event_loop().time() < deadline and not filled:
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

        await page.goto("https://www.trustpilot.com/users/connect",
                        wait_until="domcontentloaded", timeout=60000)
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


'''

p = Path("browser.py")
src = p.read_text(encoding="utf-8")
start = src.index('    code_el = page.locator(')
m = re.search(r"\nasync def ", src[start:])
end = start + m.start() + 1 if m else len(src)
p.write_text(src[:start] + NEW + src[end:], encoding="utf-8")
print("kod czytany w tle")
