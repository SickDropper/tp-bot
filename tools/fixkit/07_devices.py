# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / "devices.py"
s = P.read_text(encoding="utf-8")

if "fonts_missing" in s:
    raise SystemExit("devices.py: juz latany")

STARY = '        dev["id"] = _skrot(dev)\n        return dev'
NOWY = '''        dev["arch"] = "arm" if rodzina == "android" else "x86"
        dev["model"] = (dev["ua_plat"].split("; ")[-1]
                        if rodzina == "android" else "")
        dev["osv"] = {"win": "15.0.0", "mac": "14.6.0",
                      "android": "14.0.0"}[rodzina]
        dev["mtw"] = rnd.uniform(-0.005, 0.005)
        dev["fonts_missing"] = (["Segoe UI", "Calibri", "Cambria"]
                                if rodzina == "android" else
                                ["Roboto", "Noto Sans", "Droid Sans"]
                                if rodzina == "mac" else
                                ["SF Pro", "Helvetica Neue", "Menlo"])
        dev["id"] = _skrot(dev)
        return dev'''

if STARY not in s:
    raise SystemExit("devices.py: nie znaleziono zakonczenia build()")
s = s.replace(STARY, NOWY, 1)

s = s.replace('''    screen=(1920, 1080), dpr=1.0, cores=8, mem=8, touch=0,
)''', '''    screen=(1920, 1080), dpr=1.0, cores=8, mem=8, touch=0,
    arch="x86", model="", osv="15.0.0", mtw=0.0,
    fonts_missing=["Roboto", "Noto Sans"],
)''')

s = s.replace('''                   dev["cores"], dev["mem"]))''',
              '''                   dev["cores"], dev["mem"], dev.get("model", "")))''')

P.write_text(s, encoding="utf-8")
print("devices.py: arch/model/osv/fonty per bundle")
