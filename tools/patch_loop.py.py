# -*- coding: utf-8 -*-
import re
from pathlib import Path

# 1. aliasy plus w trybie recznym
p = Path("mailbox.py")
src = p.read_text(encoding="utf-8")
src = src.replace(
    '        if self.provider == "manual":\n'
    '            self.address = config.MAIL_FIXED_EMAIL\n'
    '            return self.address',
    '        if self.provider == "manual":\n'
    '            base = config.MAIL_FIXED_EMAIL\n'
    '            if "@" in base:\n'
    '                local, dom = base.split("@", 1)\n'
    '                if "+" not in local:\n'
    '                    local += "+" + "".join(secrets.choice(ALPHABET) for _ in range(8))\n'
    '                base = local + "@" + dom\n'
    '            self.address = base\n'
    '            return self.address')
p.write_text(src, encoding="utf-8")

# 2. czekanie na stan zamiast natychmiastowego sprawdzania URL
NEW = '''        await page.wait_for_timeout(1200)
        await _snap(page, "06b-after-continue-" + str(round_))

        for _ in range(18):
            if page.is_closed():
                pages = page.context.pages
                page = pages[-1] if pages else await page.context.new_page()
            if "/users/connect" not in page.url:
                state = "logged"
                break
            try:
                if await name.count() and await name.first.is_visible():
                    state = "name"
                    break
            except Exception:
                pass
            await page.wait_for_timeout(1000)
        if state != "none":
            break

'''

b = Path("browser.py")
s = b.read_text(encoding="utf-8")
old_start = s.index('        await page.wait_for_timeout(3000)\n'
                    '        await _snap(page, "06b-after-continue-"')
old_end = s.index('        try:\n            await name.wait_for(state="visible", timeout=6000)')
s = s[:old_start] + NEW + s[old_end:]
b.write_text(s, encoding="utf-8")
print("aliasy plus i czekanie na stan")
