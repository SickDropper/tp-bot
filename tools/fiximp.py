# -*- coding: utf-8 -*-
"""Wpina loopfix na poczatek scheduler.py."""
from pathlib import Path

p = Path("scheduler.py")
t = p.read_text("utf-8")
if "import loopfix" in t:
    print("juz jest")
    raise SystemExit
t = t.replace("import asyncio\n", "import asyncio\n\nimport loopfix  # noqa: F401\n", 1)
p.write_text(t, "utf-8")
print("loopfix wpiete")
