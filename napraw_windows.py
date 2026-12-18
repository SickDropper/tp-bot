# -*- coding: utf-8 -*-
"""Windows: latch czasu petli + brak dlugiego wait_for na kod.

python napraw_windows.py --dry
python napraw_windows.py
"""
import py_compile
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DRY = "--dry" in sys.argv
BAK = ".przed-win.bak"
zmiany, bledy = 0, 0


def podmien(old, new, tag):
    global zmiany, bledy
    p = ROOT / "browser.py"
    s = p.read_text(encoding="utf-8")
    if new in s:
        print("  pomijam (juz poprawione):", tag)
        return
    if old not in s:
        print("  NIE ZNALEZIONO:", tag)
        bledy += 1
        return
    if DRY:
        print("  [dry] podmienilbym:", tag)
        zmiany += 1
        return
    b = p.with_name(p.name + BAK)
    if not b.exists():
        shutil.copy2(p, b)
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    print("  poprawiono:", tag)
    zmiany += 1


def main():
    print("1) latch czasu petli")
    podmien('''_p = None
_major = None''', '''_p = None
_major = None

import sys as _sys

if _sys.platform == "win32":
    import asyncio as _aio

    class _LatchPolicy(_aio.DefaultEventLoopPolicy):
        """loop.time() nie moze sie cofac - inaczej assert w win/core.c."""

        def new_event_loop(self):
            loop = super().new_event_loop()
            orig = loop.time
            stan = [orig()]

            def czas():
                v = orig()
                if v < stan[0]:
                    v = stan[0]
                stan[0] = v
                return v

            loop.time = czas
            return loop

    _aio.set_event_loop_policy(_LatchPolicy())''', "latch czasu")

    print("2) kod bez dlugiego wait_for")
    podmien('''            else:
                try:
                    code = await asyncio.wait_for(asyncio.shield(code_task),
                                                  timeout=KOD_SEK)
                except (asyncio.TimeoutError, MailTimeout):
                    code = None
                except Exception:
                    code = None''', '''            else:
                for _ in range(KOD_SEK):
                    if code_task.done():
                        break
                    await page.wait_for_timeout(1000)
                if code_task.done():
                    try:
                        code = code_task.result()
                    except Exception:
                        code = None
                else:
                    code = None''', "odpytywanie kodu")

    print("\nzmian:", zmiany, "| bledow:", bledy)
    if DRY:
        print("tryb --dry, nic nie zapisano")
        return
    if bledy:
        print("UWAGA: czesc blokow nie znaleziona.")
    py_compile.compile(ROOT / "browser.py", doraise=True)
    print("browser.py: skladnia OK")


if __name__ == "__main__":
    main()
