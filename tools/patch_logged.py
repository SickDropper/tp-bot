# -*- coding: utf-8 -*-
from pathlib import Path

p = Path("browser.py")
s = p.read_text(encoding="utf-8")
s = s.replace(
    "                  await page.locator(code_sel).count(), page.url)\n",
    "                  await page.locator(code_sel).count(), page.url)\n"
    "            if \"/users/connect\" not in page.url:\n"
    "                filled = True\n"
    "                break\n", 1)
p.write_text(s, encoding="utf-8")
print("wyjscie po zalogowaniu")
