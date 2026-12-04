# -*- coding: utf-8 -*-
import json
import re
import sys
from collections import Counter

import config
import content

PER_DOMAIN = 12
MIN_SHORT = 3
MIN_3 = 1
MIN_2 = 1
MAX_OPEN = 3

FLOORS = ((2, 0.015), (3, 0.045), (4, 0.15), (5, 0.5))


def sentences(text):
    return len(re.findall(r"[.!?]", text))


def deep(sigs):
    errs = []
    items = list(sigs.items())
    for i, (h, (s, n)) in enumerate(items):
        for h2, (s2, n2) in items[i + 1:]:
            if abs(n2 - n) > 0.4 * n or not s or not s2:
                continue
            if len(s & s2) / len(s | s2) >= content.JACCARD:
                errs.append("blizniak %s i %s" % (h, h2))
    return errs


def main():
    with open(config.CONTENT_BANK, encoding="utf-8") as f:
        bank = json.load(f)

    errors = []
    hashes = Counter()
    opens = Counter()
    stars_all = Counter()
    sigs = {}

    for nr, items in bank.items():
        bands = Counter(content.band(i.get("text") or "") for i in items)
        stars_dom = Counter(i.get("stars") for i in items)
        opens_dom = Counter(content.open5(i.get("text") or "") for i in items)

        if len(items) < PER_DOMAIN:
            errors.append("nr %s: tylko %d wpisow" % (nr, len(items)))
        if bands["s"] < MIN_SHORT:
            errors.append("nr %s: tylko %d krotkich" % (nr, bands["s"]))
        if stars_dom.get(3, 0) < MIN_3:
            errors.append("nr %s: brak wpisu 3*" % nr)
        if stars_dom.get(2, 0) < MIN_2:
            errors.append("nr %s: brak wpisu 2*" % nr)
        for o, c in opens_dom.items():
            if c > 1:
                errors.append("nr %s: otwarcie %r powtorzone w domenie" % (nr, o))

        for it in items:
            h = it.get("h")
            text = it.get("text") or ""
            title = it.get("title") or ""
            n = len(content.words(text))
            stars_all[it.get("stars")] += 1
            hashes[h] += 1
            opens[content.open5(text)] += 1
            sigs[h] = (set(content.sig(text)), n)

            if not h:
                errors.append("nr %s: brak h" % nr)
            if not (1 <= len(title.split()) <= 7):
                errors.append("nr %s: tytul %r" % (nr, title))
            if n > content.S_MAX and sentences(text) < max(1, n // 20):
                errors.append("nr %s: za malo zdan" % nr)
            if n < 1:
                errors.append("nr %s: tekst pusty" % nr)
            if it.get("stars") not in (2, 3, 4, 5):
                errors.append("nr %s: gwiazdki %r" % (nr, it.get("stars")))
            if not isinstance(it.get("days_back"), int):
                errors.append("nr %s: brak dni wstecz" % nr)
            if not isinstance(it.get("incentivized"), bool):
                errors.append("nr %s: brak flagi zachecona" % nr)
            if "-" in text:
                errors.append("nr %s: myslnik" % nr)

    for h, c in hashes.items():
        if c > 1:
            errors.append("hash %s powtorzony %d razy" % (h, c))
    for o, c in opens.items():
        if c > MAX_OPEN:
            errors.append("otwarcie %r powtorzone %d razy" % (o, c))

    total = sum(stars_all.values())
    if total:
        for s, floor in FLOORS:
            if stars_all[s] / total < floor:
                errors.append("gwiazdka %d: %.1f%% banku" % (s, 100 * stars_all[s] / total))

    if "--deep" in sys.argv:
        errors.extend(deep(sigs))

    for e in errors[:100]:
        print("BLAD", e)
    print("wpisy: %d, bledy: %d" % (total, len(errors)))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
