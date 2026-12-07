# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / "tools" / "check.py"
s = P.read_text(encoding="utf-8")

if "async def _brak(" in s:
    raise SystemExit("check.py: juz latany")

i = s.index("async def one(page, post):")
j = s.index("\n\nasync def main():")

NOWE = '''def _brak(kod, tytul, tresc):
    if kod in (404, 410):
        return True
    return any(k in tresc or k in tytul for k in (
        "404", "ups!", "nie znaleziono", "nie została znaleziona",
        "page not found", "strona, której szukasz", "not found"))


async def _czekaj_na_profil(page, post, powod):
    link = await _rozwiąż(page, post)
    if link:
        db.conn().execute("UPDATE posts SET url=? WHERE id=?", (link, post["id"]))
        db.conn().commit()
        return "url poprawiony"
    if _wiek(post) >= config.POST_TTL_DAYS * 86400:
        db.mark_deleted(post["nr"], post["h"], post["id"])
        _oznacz(post["id"], "deleted", "opinia usunieta")
        nxt = (_now() + timedelta(days=config.RECHECK_DAYS[1])
               ).isoformat(timespec="seconds")
        db.conn().execute("UPDATE posts SET check_at=? WHERE id=?",
                          (nxt, post["id"]))
        db.conn().commit()
        return "usunieta"
    nxt = (_now() + timedelta(hours=2)).isoformat(timespec="seconds")
    db.conn().execute("UPDATE posts SET check_at=? WHERE id=?", (nxt, post["id"]))
    db.conn().commit()
    return "oczekuje (" + powod + ")"


async def one(page, post):
    url = post["url"] or ""

    if not url or "/submitted/" in url:
        url = await _rozwiąż(page, post)
        if not url:
            return await _czekaj_na_profil(page, post, "brak url")

    kod, tytul, tresc = 0, "", ""
    for proba in range(2):
        try:
            odp = await page.goto(url, wait_until="domcontentloaded", timeout=45000)
        except Exception as e:
            print("   exc:", type(e).__name__, str(e)[:120])
            return "retry"
        await page.wait_for_timeout(2500)
        kod = odp.status if odp else 0
        kod, tytul, tresc = await _czekaj(page, kod)
        if kod == 403 or "verifying connection" in tytul:
            return "retry 403"
        if not _brak(kod, tytul, tresc):
            break
        if proba == 1:
            break
        nowy = await _rozwiąż(page, post)
        if not nowy:
            break
        url = nowy

    if _brak(kod, tytul, tresc):
        return await _czekaj_na_profil(page, post, "404")

    if any(k in tresc for k in ("oczekując", "oczekuje", "pending",
                                "not yet published", "w trakcie weryfikacji")):
        return await _czekaj_na_profil(page, post, "oczekuje")

    zaczep = " ".join(_pole(post["id"], ("text", "tresc")).lower().split())[:45]
    trafiona = bool(zaczep) and zaczep in tresc
    mocne = any(k in tresc for k in ("data doświadczenia", "zweryfikowana",
                                     "przydatna", "udostępnij", "oznacz jako"))
    if trafiona or mocne:
        db.mark_visible(post["nr"], post["id"])
        if not post["confirmed_at"]:
            db.mark_confirmed(post["nr"], post["id"])
            dni = random.randint(*config.RECHECK_DAYS)
            nxt = (_now() + timedelta(days=dni)).isoformat(timespec="seconds")
            db.conn().execute("UPDATE posts SET check_at=? WHERE id=?",
                              (nxt, post["id"]))
            db.conn().commit()
        _oznacz(post["id"], "done", "")
        return "widoczna"

    return "retry"'''

s = s[:i] + NOWE + s[j:]
P.write_text(s, encoding="utf-8")
print("check.py: 404 -> najpierw profil, potem 7 dni; pending nie jest usunieciem")
