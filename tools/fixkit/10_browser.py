# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / "browser.py"
s = P.read_text(encoding="utf-8")

if "config.TYPING_DELAY" in s:
    raise SystemExit("browser.py: juz latany")


def sub(old, new, tag):
    global s
    if old not in s:
        raise SystemExit("BLOK: " + tag)
    s = s.replace(old, new, 1)


# jedno wstrzykniecie: tylko kontekst
sub('''    page = ctx.pages[0] if ctx.pages else await ctx.new_page()
    _bind(page, script)
    await page.add_init_script(script)''',
    '''    page = ctx.pages[0] if ctx.pages else await ctx.new_page()
    _bind(page, script)''',
    "inject")

# szablon dostaje wersje Chrome
sub('''    script = fp_inject.INIT % {
        "device": json.dumps(dev),
        "canvas_seed": ident["canvas_seed"],
        "audio_seed": ident["audio_seed"],
    }''',
    '''    script = fp_inject.INIT % {
        "device": json.dumps(dev),
        "canvas_seed": ident["canvas_seed"],
        "audio_seed": ident["audio_seed"],
        "major": '"' + major + '"',
    }''',
    "major")

# guard pustej domeny
sub('''async def assert_target(page, target):
    want = bare(target["domain"])''',
    '''async def assert_target(page, target):
    want = bare(target["domain"])
    if not want:
        return''',
    "target guard")

# rozgrzewka: czytanie opinii + wejscie na strone firmy + dwell
sub('''async def warmup(page, target):
    prof = target.get("profile") or ""
    if prof:
        try:
            await _goto(page, prof, wait_until="domcontentloaded", timeout=45000)
            await page.wait_for_timeout(1200)
            for _ in range(2):
                await page.mouse.wheel(0, 700)
                await page.wait_for_timeout(900)
        except Exception:
            pass
    await page.wait_for_timeout(random.randint(20000, 50000))''',
    '''async def warmup(page, target):
    prof = target.get("profile") or ""
    if prof:
        try:
            await _goto(page, prof, wait_until="domcontentloaded", timeout=45000)
            await page.wait_for_timeout(random.randint(1800, 3600))
            for _ in range(random.randint(2, 4)):
                await page.mouse.wheel(0, random.randint(350, 900))
                await page.wait_for_timeout(random.randint(900, 2200))
            karty = page.locator('article a[href*="/reviews/"]')
            for i in range(min(await karty.count(), random.randint(*config.READ_REVIEWS))):
                try:
                    await karty.nth(i).click(timeout=6000)
                    await page.wait_for_timeout(random.randint(2500, 6000))
                    for _ in range(random.randint(1, 3)):
                        await page.mouse.wheel(0, random.randint(300, 800))
                        await page.wait_for_timeout(random.randint(700, 1800))
                    await page.go_back(wait_until="domcontentloaded", timeout=30000)
                    await page.wait_for_timeout(random.randint(900, 2000))
                except Exception:
                    break
            if random.random() < 0.45:
                try:
                    await page.mouse.wheel(0, 2400)
                    await page.wait_for_timeout(1200)
                except Exception:
                    pass
        except Exception:
            pass
    await page.wait_for_timeout(random.randint(20000, 45000))''',
    "warmup")

# formularz: pisanie z opoznieniem, pauzy, namysl
sub('''    await page.wait_for_timeout(600)
    await _fill(page, ["textarea"], body["text"])
    await _fill(page, ['input[name="title"]', 'input[placeholder*="tytu"]',
                       'input[type="text"]'], body["title"])''',
    '''    await page.wait_for_timeout(random.randint(700, 1600))
    await _wpisz(page, "textarea", body["text"])
    await page.wait_for_timeout(random.randint(900, 2400))
    await _wpisz(page, 'input[name="title"], input[placeholder*="tytu"],'
                       ' input[type="text"]', body["title"])
    await page.wait_for_timeout(random.randint(*config.TYPING_DELAY) * 4)''',
    "formularz")

# opoznienie pisania z konfiguracji
sub('        await page.keyboard.type(tekst, delay=30)',
    '        await page.keyboard.type(tekst, delay=random.randint(*config.TYPING_DELAY))',
    "delay")

# namysl przed submitem
sub('''async def submit(page):
    await dismiss_consent(page)
    await page.wait_for_timeout(1200)''',
    '''async def submit(page):
    await dismiss_consent(page)
    await page.wait_for_timeout(random.randint(2000, 5000))
    for _ in range(random.randint(1, 3)):
        await page.mouse.wheel(0, -random.randint(200, 600))
        await page.wait_for_timeout(random.randint(600, 1500))
    await page.mouse.wheel(0, 900)
    await page.wait_for_timeout(random.randint(800, 2000))''',
    "submit dwell")

# rozpoznanie stanu oczekiwania
sub('''    href = await _review_link(page)

    if "/evaluate/" in page.url:''',
    '''    href = await _review_link(page)

    try:
        tresc = (await page.evaluate(
            "() => document.body.innerText.slice(0, 1200)")).lower()
    except Exception:
        tresc = ""
    if any(k in tresc for k in ("oczekuje", "pending", "moderacj", "sprawdz")):
        await _snap(page, "10c-pending")

    if "/evaluate/" in page.url:''',
    "pending")

P.write_text(s, encoding="utf-8")
print("browser.py: jedno wstrzykniecie, czytanie opinii, pisanie z opoznieniem")
