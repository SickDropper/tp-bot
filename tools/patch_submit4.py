# -*- coding: utf-8 -*-
import re
from pathlib import Path

NEW = '''async def submit(page):
    await dismiss_consent(page)
    await page.wait_for_timeout(1200)

    cb = page.locator('input[data-testid="incentivised-checkbox"]:visible, '
                      'form input[type="checkbox"]:visible')
    if await cb.count():
        try:
            await cb.first.check()
        except Exception:
            await cb.first.click(force=True)
        await page.wait_for_timeout(600)

    await page.keyboard.press("End")
    await page.wait_for_timeout(1000)

    sels = ['button:has-text("Wyślij")', 'button:has-text("Opublikuj")',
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

    before = page.url
    await btn.scroll_into_view_if_needed()
    await page.wait_for_timeout(400)
    await btn.click(force=True)

    try:
        await page.wait_for_function("u => location.href !== u", before, timeout=25000)
    except Exception:
        pass
    await page.wait_for_timeout(4000)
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


'''

p = Path("browser.py")
src = p.read_text(encoding="utf-8")
start = src.index("async def submit(")
m = re.search(r"\nasync def ", src[start + 10:])
end = start + 10 + m.start() + 1 if m else len(src)
p.write_text(src[:start] + NEW + ("" if end == len(src) else "\n\n") + src[end:],
             encoding="utf-8")
print("submit z weryfikacja")
