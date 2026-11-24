import hashlib, random, secrets

import devices, names


def build(target_nr, market, avoid=()):
    seed = secrets.token_hex(8)
    rnd = random.Random(int(hashlib.sha256(seed.encode()).hexdigest(), 16))
    mob = [d for d in devices.MOBILE if d["id"] not in avoid]
    dsk = [d for d in devices.DESKTOP if d["id"] not in avoid]
    if rnd.random() < 0.65 and mob:
        dev = rnd.choice(mob)
    else:
        dev = rnd.choice(dsk or devices.DEVICES)
    return {
        "id": seed, "seed": seed, "target_nr": target_nr, "device": dev,
        "cc": market["cc"], "tz": market["tz"], "locale": market["locale"],
        "lang": market["lang"], "name": names.pick(market["lang"], rnd),
        "canvas_seed": rnd.randrange(1, 2**31),
        "audio_seed": rnd.randrange(1, 2**31),
        "viewport": (dev["screen"][0], dev["screen"][1] - rnd.choice([0, 40, 56, 80])),
        "ua": None, "email": None, "canvas_hash": None, "ip": None,
    }
