# -*- coding: utf-8 -*-
import re
from pathlib import Path

NEW = '''async def submit(page):
    await dismiss_consent(page)
    await page.wait_for_timeout(1200)

    btn = None
    for sel in ['button[type="submit"]', '[role="button"][type="submit"]',
                'button:has-text("Submit")', 'button:has-text("Wyślij")']:
        loc = page.locator(sel)
        for i in range(await loc.count()):
            if await loc.nth(i).is_visible():
                btn = loc.nth(i)
                break
        if btn is not None:
            break

    if btn is None:
        cands = page.locator('form button:visible, form [role="button"]:visible')
        n = await cands.count()
        if not n:
            texts = await page.locator("button").all_inner_texts()
            raise RuntimeError("brak przycisku submit; przyciski: " + repr(texts))
        btn = cands.nth(n - 1)

    before = page.url
    await btn.scroll_into_view_if_needed()
    await page.wait_for_timeout(500)
    await btn.click(force=True)

    try:
        await page.wait_for_function("u => location.href !== u", before, timeout=20000)
    except Exception:
        pass
    await page.wait_for_timeout(3000)

    frames = page.locator("iframe[src*='recaptcha']")
    for i in range(await frames.count()):
        box = await frames.nth(i).bounding_box()
        if box and box["height"] > 60 and box["width"] > 100:
            raise Captcha("captcha")

    return page.url
'''

p = Path("browser.py")
src = p.read_text(encoding="utf-8")
start = src.index("async def submit(")
m = re.search(r"\nasync def ", src[start + 10:])
end = start + 10 + m.start() + 1 if m else len(src)
p.write_text(src[:start] + NEW + ("" if end == len(src) else "\n\n") + src[end:],
             encoding="utf-8")
print("submit poprawiony")
