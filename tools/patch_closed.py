# -*- coding: utf-8 -*-
from pathlib import Path

p = Path("browser.py")
src = p.read_text(encoding="utf-8")

guard = ('        if page.is_closed():\n'
         '            pages = page.context.pages\n'
         '            page = pages[-1] if pages else await page.context.new_page()\n')

src = src.replace('    for round_ in range(5):\n',
                  '    for round_ in range(5):\n' + guard, 1)

src = src.replace('    await name.fill(ident["name"])',
                  guard + '    await name.fill(ident["name"])', 1)

src = src.replace(
    '    if "/users/connect" in page.url:\n'
    '        raise RuntimeError("kod nie zostal przyjety, URL: " + page.url)',
    '    if "/users/connect" in page.url:\n'
    '        raise RuntimeError("kod nie zostal przyjety, URL: " + page.url)\n\n'
    '    return page', 1)

p.write_text(src, encoding="utf-8")

o = Path("orchestrator.py")
s = o.read_text(encoding="utf-8")
s = s.replace("await browser.signup(page, ident, code_task)",
              "page = await browser.signup(page, ident, code_task)")
o.write_text(s, encoding="utf-8")
print("obsluga zamkniecia strony")
