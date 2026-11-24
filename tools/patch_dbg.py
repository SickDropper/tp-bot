# -*- coding: utf-8 -*-
from pathlib import Path

p = Path("browser.py")
s = p.read_text(encoding="utf-8")
s = s.replace(
    "        while asyncio.get_event_loop().time() < deadline and not filled:\n",
    "        while asyncio.get_event_loop().time() < deadline and not filled:\n"
    "            print('   [code]', attempt, code_task.done(),\n"
    "                  await page.locator(code_sel).count(), page.url)\n", 1)
p.write_text(s, encoding="utf-8")
print("podglad dodany")
