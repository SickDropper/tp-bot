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


podmien("db.py",
        '    _add_col(c, "posts", "confirmed_at", "TEXT")',
        '    _add_col(c, "posts", "confirmed_at", "TEXT")\n'
        '    _add_col(c, "posts", "identity_id", "TEXT")',
        "kolumna posts.identity_id")

podmien("db.py",
        "def note_posted(nr, body, url):",
        "def note_posted(nr, body, url, identity_id=None):",
        "note_posted sygnatura")

podmien("db.py",
        '        "INSERT INTO posts(nr,h,stars,url,at,check_at) VALUES(?,?,?,?,?,?)",\n'
        '        (nr, body["h"], body.get("stars"), url, now(), check))',
        '        "INSERT INTO posts(nr,h,stars,url,at,check_at,identity_id)"\n'
        '        " VALUES(?,?,?,?,?,?,?)",\n'
        '        (nr, body["h"], body.get("stars"), url, now(), check, identity_id))',
        "note_posted insert")

podmien("orchestrator.py",
        'db.note_posted(target["nr"], body, url)',
        'db.note_posted(target["nr"], body, url, ident["id"])',
        "note_posted wywolania", 2)

podmien("tools/check.py",
        "import config, db, outbox, unique_log",
        "import browser, config, db, identity, outbox, unique_log\n"
        "from ip_pool import Pool\n"
        "from providers import Provider\n"
        "from targets import MARKETS",
        "importy autora")

podmien("tools/check.py",
        "async def _czekaj_na_profil(page, post, powod):",
        '''async def _autor(post):
    """Sprawdza opinie zalogowany jako autor, z profilu tozsamosci."""
    if not post["identity_id"]:
        return None
    row = db.conn().execute("SELECT * FROM identities WHERE id=?",
                            (post["identity_id"],)).fetchone()
    if not row:
        return None
    hist = db.conn().execute(
        "SELECT market FROM target_history WHERE identity_id=?"
        " ORDER BY id DESC LIMIT 1", (post["identity_id"],)).fetchone()
    if not hist or hist["market"] not in MARKETS:
        return None
    ident = identity.restore(row, MARKETS[hist["market"]])
    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))
    lease = await pool.acquire(ident["cc"], ident["id"], set(), (),
                               mobile_first=False)
    ident["ip"] = lease.ip
    ctx = None
    try:
        ctx = await browser.launch(ident, lease)
        page = ctx.pages[0]
        await page.goto(post["url"], wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(3500)
        tresc = (await page.evaluate(
            "() => document.body ? document.body.innerText : ''")).lower()
        if any(k in tresc for k in ("została usunięta", "została zdjęta",
                                    "has been removed", "nie ma już")):
            return "usunieta"
        if any(k in tresc for k in ("oczekując", "pending", "w trakcie weryfikacji",
                                    "being verified", "read more")):
            return "oczekuje"
        zaczep = " ".join(_pole(post["id"], ("text", "tresc")).lower().split())[:45]
        if zaczep and zaczep in tresc:
            return "widoczna"
        return "nieznane"
    except Exception as e:
        print("   [autor]", type(e).__name__, str(e)[:120])
        return None
    finally:
        if ctx:
            try:
                await ctx.close()
            except Exception:
                pass
        try:
            await pool.burn(lease)
        except Exception:
            pass


async def _czekaj_na_profil(page, post, powod):
    wynik = await _autor(post)
    if wynik == "widoczna":
        db.mark_visible(post["nr"], post["id"])
        if not post["confirmed_at"]:
            db.mark_confirmed(post["nr"], post["id"])
            dni = random.randint(*config.RECHECK_DAYS)
            nxt = (_now() + timedelta(days=dni)).isoformat(timespec="seconds")
            db.conn().execute("UPDATE posts SET check_at=? WHERE id=?",
                              (nxt, post["id"]))
            db.conn().commit()
        _oznacz(post["id"], "done", "")
        return "widoczna (autor)"
    if wynik == "usunieta":
        db.mark_deleted(post["nr"], post["h"], post["id"])
        _oznacz(post["id"], "deleted", "opinia usunieta")
        try:
            n = await asyncio.to_thread(unique_log.bump,
                                        _pole(post["id"], ("strona", "domena")), -1)
            print("   [licznik]", n)
        except Exception:
            pass
        return "usunieta (autor)"''',
        "sprawdzanie jako autor")

podmien("tools/check.py",
        "    finally:\n        try:\n            await ctx.close()",
        "    finally:\n        try:\n            await browser.shutdown()\n        except Exception:\n            pass\n        try:\n            await ctx.close()",
        "shutdown")

print("\nzmian:", zmiany)
