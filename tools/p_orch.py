# -*- coding: utf-8 -*-
from pathlib import Path

p = Path("orchestrator.py")
s = p.read_text(encoding="utf-8")

s = s.replace("    ctx = None\n    oid = None\n    body = None\n    try:",
              "    ctx = None\n    oid = None\n    body = None\n    zostaw = False\n    try:")

s = s.replace('        db.record_identity(target["nr"], ident, lease, market_key)\n'
              '        db.warm_drop(ident["id"], "used")',
              '        db.record_identity(target["nr"], ident, lease, market_key)\n'
              '        db.warm_drop(ident["id"], "used")\n'
              '        db.verify_add(ident["id"], pid, ident["email"], url)\n'
              '        zostaw = True')

s = s.replace('        try:\n            await pool.burn(lease)\n        except Exception:\n'
              '            pass\n        shutil.rmtree(_profil(ident), ignore_errors=True)',
              '        try:\n            await pool.burn(lease)\n        except Exception:\n'
              '            pass\n        if not zostaw:\n'
              '            shutil.rmtree(_profil(ident), ignore_errors=True)')

p.write_text(s, encoding="utf-8")
print("orchestrator.py: profil zostaje, verify_add")
