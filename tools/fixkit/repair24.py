# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
zmiany = 0


def podmien(path, old, new, tag, ile=1):
    global zmiany
    p = ROOT / path
    s = p.read_text(encoding="utf-8")
    if old not in s:
        print("  pomijam (brak bloku):", tag)
        return
    p.write_text(s.replace(old, new, ile), encoding="utf-8")
    zmiany += 1
    print("  poprawiono:", tag)


# 1. wiek kont rozgrzewanych
podmien("config.py",
        'WARM_AGE_DAYS = (int(os.getenv("WARM_AGE_MIN", "1")),\n'
        '                int(os.getenv("WARM_AGE_MAX", "2")))',
        'WARM_AGE_DAYS = (int(os.getenv("WARM_AGE_MIN", "7")),\n'
        '                int(os.getenv("WARM_AGE_MAX", "14")))',
        "wiek warm")

p = ROOT / ".env"
s = p.read_text(encoding="utf-8")
if "WARM_AGE_MIN" not in s:
    s = s.rstrip("\n") + "\nWARM_AGE_MIN=7\nWARM_AGE_MAX=14\n"
    p.write_text(s, encoding="utf-8")
    zmiany += 1
    print("  dopisano .env: WARM_AGE 7-14")

# 2. fallbacki dla rynkow bez puli
podmien("targets.py",
        'FALLBACK = {\n'
        '    "LU": ["be", "fr", "de"], "MT": ["it", "en"], "LV": ["lt", "ee"],\n'
        '    "LT": ["lv", "ee"], "EE": ["lt", "lv"], "SI": ["hr", "at"],\n'
        '    "HR": ["si", "at"],\n'
        '}',
        'FALLBACK = {\n'
        '    "LU": ["be", "fr", "de"], "MT": ["it", "en"], "LV": ["lt", "ee"],\n'
        '    "LT": ["lv", "ee"], "EE": ["lt", "lv"], "SI": ["hr", "at"],\n'
        '    "HR": ["si", "at"], "RO": ["bg", "hu"], "PT": ["es"],\n'
        '    "BE": ["nl", "fr", "de"], "GR": ["bg", "it"], "SK": ["cz", "at"],\n'
        '    "BG": ["ro", "gr"], "CZ": ["sk", "at"],\n'
        '}',
        "fallbacki")

# 3. wybor kraju zamiast mlocenia rund
podmien("browser.py",
        'OSWIADCZENIE = "Przesyłając tę recenzję"',
        'OSWIADCZENIE = "Przesyłając tę recenzję"\n\n'
        'KRAJ_LABEL = {"pl": "Polska", "de": "Deutschland", "at": "Österreich",\n'
        '              "pt": "Portugal", "es": "España", "nl": "Nederland",\n'
        '              "cz": "Česko", "sv": "Sverige", "it": "Italia",\n'
        '              "fr": "France", "gb": "United Kingdom", "ie": "Ireland",\n'
        '              "gr": "Ελλάδα", "si": "Slovenija", "bg": "България",\n'
        '              "dk": "Danmark", "ee": "Eesti", "hr": "Hrvatska",\n'
        '              "hu": "Magyarország", "lt": "Lietuva", "lu": "Luxembourg",\n'
        '              "lv": "Latvija", "mt": "Malta", "ro": "România",\n'
        '              "sk": "Slovensko", "be": "België"}',
        "mapa krajow")

podmien("browser.py",
        '        if "end-of-the-line" in page.url:',
        '''        if not await page.locator(EMAIL_SEL).count():
            kraj = ident["locale"].split("-")[-1].lower()
            etykieta = KRAJ_LABEL.get(kraj)
            if etykieta:
                for sel in ('button:has-text("' + etykieta + '")',
                            'a:has-text("' + etykieta + '")'):
                    try:
                        loc = page.locator(sel).first
                        if await loc.count():
                            await loc.click(force=True, timeout=4000)
                            await page.wait_for_timeout(2500)
                            break
                    except Exception:
                        continue

        if "end-of-the-line" in page.url:''',
        "wybor kraju")

# 4. smierc sterownika = krotka kwarantanna, nie 48 h
podmien("scheduler.py",
        '        except Exception as e:\n'
        '            print("blad", t["nr"], e)\n'
        '            db.quarantine(t["nr"])',
        '        except Exception as e:\n'
        '            print("blad", t["nr"], e)\n'
        '            trup = ("Connection closed" in str(e)\n'
        '                    or "Target closed" in str(e)\n'
        '                    or "socket.send" in str(e))\n'
        '            db.quarantine(t["nr"], 2 if trup else 48)',
        "krotka kwarantanna przy trupie")

print("\nzmian:", zmiany)
