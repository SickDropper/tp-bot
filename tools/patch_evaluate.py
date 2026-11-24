# -*- coding: utf-8 -*-
from pathlib import Path

NEW = '''async def open_evaluate(page, target):
    for attempt in range(3):
        try:
            await page.goto(target["evaluate"], wait_until="domcontentloaded",
                            timeout=60000)
            break
        except Exception:
            if attempt == 2:
                raise
            await page.wait_for_timeout(3000)
    await page.wait_for_timeout(2500)
    await dismiss_consent(page)


'''

p = Path("browser.py")
src = p.read_text(encoding="utf-8")
start = src.index("async def open_evaluate(")
end = src.index("async def fill_review(")
p.write_text(src[:start] + NEW + src[end:], encoding="utf-8")
print("open_evaluate podmieniony")
