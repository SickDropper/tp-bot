import re, pathlib

P = pathlib.Path("orchestrator.py")
lines = P.read_text(encoding="utf-8").splitlines()

TRIM = [
    "            try:",
    "                browser.trim(_profil(ident))",
    "            except Exception:",
    "                pass",
]
DOUBLE = TRIM + TRIM

removed = 0
out = []
i = 0
while i < len(lines):
    if lines[i:i+len(DOUBLE)] == DOUBLE:
        out.extend(TRIM)
        i += len(DOUBLE)
        removed += 1
    else:
        out.append(lines[i])
        i += 1
lines = out
print("scalone dublety: %d" % removed)

try:
    start = next(i for i, l in enumerate(lines) if l.startswith("async def one_review"))
except StopIteration:
    raise SystemExit("BLOK: brak one_review")

close_block = [
    "        if ctx:",
    "            try:",
    "                await ctx.close()",
    "            except Exception:",
    "                pass",
]

def find_block(lines, block, start):
    n = len(block)
    for i in range(start, len(lines) - n + 1):
        if lines[i:i+n] == block:
            return i
    return -1

pos = find_block(lines, close_block, start)
if pos < 0:
    raise SystemExit("BLOK: brak bloku ctx w one_review")
insert_at = pos + len(close_block)

if lines[insert_at:insert_at+len(TRIM)] == TRIM:
    print("pomijam: trim juz jest w one_review")
else:
    lines[insert_at:insert_at] = TRIM
    print("poprawiono: trim one_review")

name = None
b = pathlib.Path("browser.py")
if b.exists():
    for m in re.finditer(r"^def (\w*debug\w*|\w*sprzataj\w*)\(", b.read_text(encoding="utf-8"), re.M):
        name = m.group(1)
        break
if name:
    call = [
        "            try:",
        "                browser.%s()" % name,
        "            except Exception:",
        "                pass",
    ]
    if ("browser.%s()" % name) not in "\n".join(lines):
        lines[insert_at+len(TRIM):insert_at+len(TRIM)] = call
        print("poprawiono: wywolanie sweepa %s" % name)
    else:
        print("pomijam: sweep juz podpiety")
else:
    print("pomijam: brak funkcji sweepa w browser.py")

P.write_text("\n".join(lines) + "\n", encoding="utf-8")
print("zmian: gotowe")
