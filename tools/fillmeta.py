# -*- coding: utf-8 -*-
import json
import random
from pathlib import Path

import config


def main():
    p = Path(config.CONTENT_BANK)
    d = json.loads(p.read_text("utf-8"))
    rnd = random.Random()
    n = 0
    for items in d.values():
        for it in items:
            if not isinstance(it.get("days_back"), int):
                it["days_back"] = rnd.randint(*config.EXP_DAYS)
                n += 1
            if not isinstance(it.get("incentivized"), bool):
                it["incentivized"] = rnd.random() < config.INCENTIVE_P
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), "utf-8")
    print("uzupelnione wpisow:", n)


if __name__ == "__main__":
    main()
