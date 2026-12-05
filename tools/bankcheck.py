# -*- coding: utf-8 -*-
import asyncio
import json
import re
import sys
from collections import Counter

import config
import content
from targets import load

MIN_PER_DOMAIN = 5
MIN_WORDS = 26
MIN_SENTENCES = 4
MAX_OPEN = 1
TITLE_MAX = 7

FLOORS = ((3, 0.04), (4, 0.10), (5, 0.5))


def sentences(text):
    return len(re.findall(r"[.!?]", text))


def deep(sigs):
    errs = []
    items = list(sigs.items())
    for i, (h, (s, n)) in enumerate(items):
        for h2, (s2, n2) in items[i + 1:]:
            if not s or not s2:
                continue
            if len(s & s2) / len(s | s2) >= content.JACCARD:
                errs.append("blizniak %s i %s" % (h, h2))
    return errs


def main():
    with open(config.CONTENT_BANK, encoding="utf-8") as f:
        bank = json.load(f)

    lang = {str(t["nr"]): t["market"]["lang"] for t in asyncio.run(load())}

    errors = []
    hashes = Counter()
    opens = Counter()
    titles = Counter()
    stars_all = Counter()
    sigs = {}

    for nr, items in bank.items():
        stars_dom = Counter(i.get("stars") for i in items)

        if nr not in lang:
            errors.append("nr %s: nie ma takiego targetu" % nr)
        if len(items) < MIN_PER_DOMAIN:
            errors.append("nr %s: tylko %d wpisow" % (nr, len(items)))
        if stars_dom.get(4, 0) < 1:
            errors.append("nr %s: brak wpisu 4*" % nr)
        if int(nr) % 3 == 0 and stars_dom.get(3, 0) < 1:
            errors.append("nr %s: brak wpisu 3*" % nr)
        if stars_dom.get(2):
            errors.append("nr %s: zostala dwojka" % nr)

        for it in items:
            h = it.get("h")
            text = it.get("text") or ""
            title = it.get("title") or ""
            n = len(content.words(text))
            stars_all[it.get("stars")] += 1
            hashes[h] += 1
            opens[content.open5(text)] += 1
            titles[title.lower()] += 1
            sigs[h] = (set(content.sig(text)), n)

            if not h:
                errors.append("nr %s: brak h" % nr)
            if nr in lang and it.get("lang") != lang[nr]:
                errors.append("nr %s: jezyk %r, rynek %r" % (nr, it.get("lang"), lang[nr]))
            if n < MIN_WORDS:
                errors.append("nr %s: %d slow" % (nr, n))
            if sentences(text) < MIN_SENTENCES:
                errors.append("nr %s: %d zdan" % (nr, sentences(text)))
            if not (2 <= len(title.split()) <= TITLE_MAX):
                errors.append("nr %s: tytul %r" % (nr, title))
            if it.get("stars") not in (3, 4, 5):
                errors.append("nr %s: gwiazdki %r" % (nr, it.get("stars")))
            if "-" in text or "–" in text:
                errors.append("nr %s: myslnik" % nr)
            if len(set(content.words(text))) < 0.45 * n:
                errors.append("nr %s: powtorzenia slow" % nr)

    for h, c in hashes.items():
        if c > 1:
            errors.append("hash %s powtorzony %d razy" % (h, c))
    for o, c in opens.items():
        if c > MAX_OPEN:
            errors.append("otwarcie %r powtorzone %d razy" % (o, c))
    for t, c in titles.items():
        if c > 1:
            errors.append("tytul %r powtorzony %d razy" % (t, c))

    total = sum(stars_all.values())
    if total:
        for s, floor in FLOORS:
            if stars_all[s] / total < floor:
                errors.append("gwiazdka %d: %.1f%% banku" % (s, 100 * stars_all[s] / total))

    errors.extend(deep(sigs))

    for e in errors[:120]:
        print("BLAD", e)
    print("wpisy: %d, bledy: %d" % (total, len(errors)))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
