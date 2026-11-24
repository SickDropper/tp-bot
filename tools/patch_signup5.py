# -*- coding: utf-8 -*-
from pathlib import Path

NEW = '''    for attempt in range(3):
        await dismiss_consent(page)
        banner = page.locator('button[data-country-banner-dismiss-button="true"]')
        if await banner.count():
            try:
                await banner.first.click(force=True)
                await page.wait_for_timeout(400)
            except Exception:
                pass

        btn = page.locator('button[data-email-lookup-button="true"], '
                           'button[name="email-lookup"]').first
        await btn.evaluate("e => e.click()")
        await page.wait_for_timeout(2000)

        try:
            await name.wait_for(state="visible", timeout=7000)
            break
        except Exception:
            pass

        await email.press("Enter")
        await page.wait_for_timeout(2000)
        await _snap(page, "06b-after-continue-" + str(attempt))

        try:
            await name.wait_for(state="visible", timeout=7000)
            break
        except Exception:
            if attempt == 2:
                ids = await page.locator("input").evaluate_all(
                    "els => els.map(e => e.id + '|' + e.name + '|' + e.type)")
                raise RuntimeError("brak pola imienia; inputy: " + repr(ids))

'''

p = Path("browser.py")
src = p.read_text(encoding="utf-8")
start = src.index("    for attempt in range(3):")
end = src.index('    await name.fill(ident["name"])')
p.write_text(src[:start] + NEW + src[end:], encoding="utf-8")
print("klik przez DOM")
