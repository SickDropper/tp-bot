import pathlib
P = pathlib.Path("tools/xoauth.py")
s = P.read_text(encoding="utf-8")

old_load = "def _load():\n    return json.loads(STORE.read_text(\"utf-8\")) if STORE.exists() else {}"
new_load = "def _load():\n    try:\n        t = STORE.read_text(\"utf-8\")\n        return json.loads(t) if t.strip() else {}\n    except Exception:\n        return {}"

old_save = "def _save(d):\n    STORE.parent.mkdir(parents=True, exist_ok=True)\n    STORE.write_text(json.dumps(d, ensure_ascii=False, indent=2), \"utf-8\")"
new_save = "def _save(d):\n    STORE.parent.mkdir(parents=True, exist_ok=True)\n    tmp = STORE.with_suffix(\".json.tmp\")\n    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2), \"utf-8\")\n    os.replace(tmp, STORE)"

if new_load in s:
    print("pomijam: _load")
else:
    if old_load not in s:
        raise SystemExit("BLOK: _load")
    s = s.replace(old_load, new_load)
    print("poprawiono: _load")

if new_save in s:
    print("pomijam: _save")
else:
    if old_save not in s:
        raise SystemExit("BLOK: _save")
    s = s.replace(old_save, new_save)
    print("poprawiono: _save")

if "\nimport os\n" not in s:
    s = s.replace("import json\n", "import json\nimport os\n", 1)
    print("poprawiono: import os")

P.write_text(s, encoding="utf-8")
print("gotowe")
