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


podmien("config.py", 'PROFILE_DIR = _abs("data/profiles")',
        'PROFILE_DIR = _abs(os.getenv("PROFILE_DIR", "data/profiles"))',
        "PROFILE_DIR z env")
podmien("config.py", 'PROFILE_KEEP_DAYS = int(os.getenv("PROFILE_KEEP_DAYS", "30"))',
        'PROFILE_KEEP_DAYS = int(os.getenv("PROFILE_KEEP_DAYS", "7"))', "retencja 7")

podmien("browser.py", "async def shutdown():",
        "CACHE = (\"Default/Cache\", \"Default/Code Cache\", \"Default/GPUCache\",\n"
        "         \"Default/DawnCache\", \"Default/DawnGraphiteCache\",\n"
        "         \"Default/DawnWebGPUCache\", \"Default/Media Cache\",\n"
        "         \"Default/Service Worker/CacheStorage\",\n"
        "         \"Default/Service Worker/ScriptCache\",\n"
        "         \"ShaderCache\", \"GrShaderCache\", \"GraphiteDawnCache\")\n\n\n"
        "def trim(profil):\n"
        "    import shutil\n"
        "    for wzg in CACHE:\n"
        "        shutil.rmtree(os.path.join(profil, wzg), ignore_errors=True)\n\n\n"
        "async def shutdown():", "trim")

podmien("browser.py",
        '            "--disable-blink-features=AutomationControlled",\n        ],',
        '            "--disable-blink-features=AutomationControlled",\n'
        '            "--disk-cache-size=1",\n'
        '            "--media-cache-size=1",\n'
        '            "--disable-gpu-shader-disk-cache",\n        ],',
        "limity cache")

podmien("orchestrator.py",
        '        try:\n            await ctx.close()\n        except Exception:\n            pass',
        '        try:\n            await ctx.close()\n        except Exception:\n            pass\n'
        '        try:\n            browser.trim(_profil(ident))\n        except Exception:\n            pass',
        "trim w orchestratorze", 2)

podmien("tools/check.py",
        '        if ctx:\n            try:\n                await ctx.close()',
        '        if ctx:\n            try:\n                await ctx.close()\n'
        '                browser.trim(config.PROFILE_DIR + "/" + ident["id"])\n'
        '            except Exception:\n                pass\n'
        '            try:\n                await ctx.close()',
        "trim w check")

# profil kasujemy od razu po potwierdzeniu, jesli weryfikacja juz nie czeka
podmien("db.py", "def prune_used(keep_days=3):",
        "def verify_wait(identity_id):\n"
        "    return conn().execute(\"SELECT 1 FROM verify_queue WHERE identity_id=?\"\n"
        "                          \" AND state='wait'\", (identity_id,)).fetchone() is not None\n\n\n"
        "def prune_used(keep_days=3):", "verify_wait")

podmien("tools/check.py",
        '            dni = random.randint(*config.RECHECK_DAYS)',
        '            if not db.verify_wait(post["identity_id"]):\n'
        '                import shutil as _sh\n'
        '                _sh.rmtree(config.PROFILE_DIR + "/" + post["identity_id"],\n'
        '                           ignore_errors=True)\n'
        '            dni = random.randint(*config.RECHECK_DAYS)',
        "kasowanie po potwierdzeniu")

podmien(".env.example", "PROFILE_KEEP_DAYS=30", "PROFILE_KEEP_DAYS=7", "env retencja")

print("\nzmian:", zmiany)
