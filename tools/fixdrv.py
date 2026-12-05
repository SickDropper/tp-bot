# -*- coding: utf-8 -*-
"""Dodaje restart sterownika po jego smierci."""
from pathlib import Path

p = Path("browser.py")
t = p.read_text("utf-8")
if "async def _launch(" in t:
    print("juz poprawione")
    raise SystemExit

t = t.replace("async def launch(ident, lease):",
              "async def _launch(ident, lease):", 1)
t += '''

def reset_driver():
    global _p, _major
    _p = None
    _major = None


async def launch(ident, lease):
    """Uruchamia kontekst, po smierci sterownika podnosi go jeszcze raz."""
    for proba in range(2):
        try:
            return await _launch(ident, lease)
        except Exception as e:
            tekst = str(e)
            trup = ("Connection closed" in tekst or "Target closed" in tekst
                    or "socket.send() raised exception" in tekst)
            if proba == 1 or not trup:
                raise
            print("   [driver] restart po:", tekst[:90])
            reset_driver()
            await asyncio.sleep(3)
'''
p.write_text(t, "utf-8")
print("launch zabezpieczone")
