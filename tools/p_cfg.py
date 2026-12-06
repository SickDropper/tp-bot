# -*- coding: utf-8 -*-
from pathlib import Path

p = Path("config.py")
s = p.read_text(encoding="utf-8")
if "WARM_BROWSE_MIN" not in s:
    s = s.replace('WARM_TTL_DAYS = int(os.getenv("WARM_TTL_DAYS", "12"))',
                  'WARM_TTL_DAYS = int(os.getenv("WARM_TTL_DAYS", "12"))\n'
                  'WARM_BROWSE_MIN = int(os.getenv("WARM_BROWSE_MIN", "2"))\n'
                  'WARM_BROWSE_GAP_H = float(os.getenv("WARM_BROWSE_GAP_H", "6"))\n'
                  'VERIFY_DELAY_H = (float(os.getenv("VERIFY_DELAY_MIN", "2")),\n'
                  '                  float(os.getenv("VERIFY_DELAY_MAX", "20")))\n'
                  'PROFILE_KEEP_DAYS = int(os.getenv("PROFILE_KEEP_DAYS", "3"))')
    p.write_text(s, encoding="utf-8")
    print("config.py: dodane parametry przegladania i weryfikacji")
else:
    print("config.py: juz jest")
