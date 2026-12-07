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


# 1. nie kolejkuj targetu, dopoki poprzednia opinia wisi niepotwierdzona
podmien("db.py",
        '        "   (CASE WHEN COALESCE(first_seen,\'\') > ? THEN 1 ELSE 99 END)"\n'
        '        " ORDER BY next_due_at LIMIT ?",',
        '        "   (CASE WHEN COALESCE(first_seen,\'\') > ? THEN 1 ELSE 99 END)"\n'
        '        " AND NOT EXISTS (SELECT 1 FROM posts p WHERE p.nr=targets_state.nr"\n'
        '        "   AND p.state=\'posted\')"\n'
        '        " ORDER BY next_due_at LIMIT ?",',
        "bez zbierania w kolejce")

# 2. tytuly: 3-5 slow, bez przecinkow
podmien("content.py", "TITLE_MIN, TITLE_MAX = 3, 7", "TITLE_MIN, TITLE_MAX = 3, 5",
        "dlugosc tytulu")
podmien("content.py",
        "    if open4(tytul) == open4(tekst):\n        return False",
        "    if open4(tytul) == open4(tekst):\n        return False\n"
        "    if \",\" in (tytul or \"\") or \" - \" in (tytul or \"\"):\n        return False",
        "bez przecinkow w tytule")
podmien("content.py",
        '        if len(w) >= n:\n            return " ".join(w[:n]).capitalize()',
        '        if len(w) >= n:\n'
        '            return " ".join(w[:n]).replace(",", "").capitalize()',
        "synteza tytulu bez przecinkow")

# 3. jezyk: fallback zamiast kwarantanny
podmien("content.py",
        "    if want_lang and any(c.get(\"lang\") for c in wpisy):\n"
        "        wpisy = [c for c in wpisy if c.get(\"lang\") == want_lang]\n"
        "        if not wpisy:\n"
        "            raise WrongLanguage(str(target[\"nr\"]) + \" \" + str(want_lang))",
        "    if want_lang and any(c.get(\"lang\") for c in wpisy):\n"
        "        w_lang = [c for c in wpisy if c.get(\"lang\") == want_lang]\n"
        "        if w_lang:\n"
        "            wpisy = w_lang",
        "jezyk z fallbackiem")

# 4. adresy z imienia i nazwiska
podmien("mailbox.py",
        "    def __init__(self, proxy=None):\n        self.proxy = proxy",
        "    def __init__(self, proxy=None, name=None):\n        self.proxy = proxy\n"
        "        self.name = name",
        "Mailbox name")

podmien("mailbox.py",
        "def _rand_local(n=12):",
        "def _local_from(name):\n"
        "    if not name:\n"
        "        return _rand_local(12)\n"
        "    baza = unicodedata.normalize(\"NFKD\", name.lower())\n"
        "    baza = \"\".join(c for c in baza if not unicodedata.combining(c))\n"
        "    baza = re.sub(r\"[^a-z0-9]+\", \".\", baza).strip(\".\")\n"
        "    if not baza:\n"
        "        return _rand_local(12)\n"
        "    return baza + str(secrets.randbelow(90) + 10)\n\n\n"
        "def _rand_local(n=12):",
        "_local_from")

podmien("mailbox.py", "import asyncio, email, imaplib, json, os, random, re, secrets, string, time",
        "import asyncio, email, imaplib, json, os, random, re, secrets, string, time\n"
        "import unicodedata", "import unicodedata")

podmien("mailbox.py", "            local = _rand_local(10)", "            local = _rand_local(10)",
        "ms bez zmian")
podmien("mailbox.py", "            addr = _rand_local() + \"@\" + secrets.choice(domains)",
        "            addr = _local_from(self.name) + \"@\" + secrets.choice(domains)",
        "tm z nazwiska")

podmien("orchestrator.py", "    box = Mailbox(proxy=lease.url)",
        "    box = Mailbox(proxy=lease.url, name=ident[\"name\"])", "mail z nazwiska", 2)

# 5. profil i skrzynka zyja 90 dni
podmien("config.py", 'PROFILE_KEEP_DAYS = int(os.getenv("PROFILE_KEEP_DAYS", "30"))',
        'PROFILE_KEEP_DAYS = int(os.getenv("PROFILE_KEEP_DAYS", "90"))', "profil 90")
podmien("config.py", 'MAIL_KEEPALIVE_DAYS = int(os.getenv("MAIL_KEEPALIVE_DAYS", "30"))',
        'MAIL_KEEPALIVE_DAYS = int(os.getenv("MAIL_KEEPALIVE_DAYS", "90"))', "skrzynka 90")
podmien(".env.example", "PROFILE_KEEP_DAYS=30", "PROFILE_KEEP_DAYS=90", "env profil")
podmien(".env.example", "MAIL_KEEPALIVE_DAYS=30", "MAIL_KEEPALIVE_DAYS=90", "env skrzynka")

print("\nzmian:", zmiany)
