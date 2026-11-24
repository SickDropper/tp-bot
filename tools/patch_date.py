# -*- coding: utf-8 -*-
from pathlib import Path

p = Path("browser.py")
src = p.read_text(encoding="utf-8")

if "import datetime" not in src:
    src = src.replace("import json\n", "import datetime\nimport json\n", 1)

NEW = '''    d = datetime.date.today().isoformat()
    el = page.locator('input[data-date-of-experience-input="true"], '
                      '#review-date-of-experience')
    if await el.count():
        await el.first.fill(d)
        await el.first.dispatch_event("change")
    await page.wait_for_timeout(500)


'''

src = src.replace("async def submit(page):", NEW + "async def submit(page):", 1)
p.write_text(src, encoding="utf-8")
print("data doświadczenia dodana")
