# -*- coding: utf-8 -*-
from pathlib import Path

p = Path("browser.py")
s = p.read_text(encoding="utf-8")

s = s.replace(
    "    sels = ['button:has-text(\"Wyślij\")', 'button:has-text(\"Opublikuj\")',",
    "    sels = ['button[data-submit-review-button=\"true\"]',\n"
    "            'button:has-text(\"Wyślij\")', 'button:has-text(\"Opublikuj\")',", 1)

s = s.replace(
    '''    try:
        await page.wait_for_function("u => location.href !== u", before, timeout=25000)
    except Exception:
        pass
    await page.wait_for_timeout(4000)
    await _snap(page, "10-submitted")''',
    '''    for _ in range(30):
        await page.wait_for_timeout(2000)
        if "/evaluate/" not in page.url:
            break
        try:
            if not await page.locator('[data-submit-review-button="true"]').first.is_disabled():
                break
        except Exception:
            break
    await page.wait_for_timeout(2000)
    await _snap(page, "10-submitted")''', 1)

p.write_text(s, encoding="utf-8")
print("submit czeka na wyslanie")
