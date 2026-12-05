import hashlib
import random
import secrets

import devices
import names


def _rnd_for(seed):
    return random.Random(int(hashlib.sha256(seed.encode()).hexdigest(), 16))


def _name_free(n, days):
    try:
        import db
        return db.name_free(n, days)
    except Exception:
        return True


def _fp_seen(dev_id, seed):
    try:
        import db
        return db.fp_seen(dev_id, seed)
    except Exception:
        return False


def _zajete(target_nr):
    imi = set()
    try:
        import db
        for r in db.last_identities(target_nr, 8):
            imi.add(r["name"])
    except Exception:
        pass
    return imi


def _pick_name(lang, rnd, banned):
    for days in (120, 60, 30, 0):
        for _ in range(40):
            n = names.pick(lang, rnd)
            if n in banned:
                continue
            if days and not _name_free(n, days):
                continue
            return n
    for _ in range(200):
        n = names.pick(lang, rnd)
        if n not in banned:
            return n
    return names.pick(lang, rnd)


def build(target_nr, market, avoid=(), banned_names=()):
    ids = {d["id"] for d in devices.DEVICES}
    aw = set(avoid)
    bn = set(banned_names)

    if aw and not (aw & ids):
        bn |= aw
        aw = set()

    bn |= _zajete(target_nr)

    seed = secrets.token_hex(8)
    rnd = _rnd_for(seed)
    dev = devices.build(rnd)

    h = hashlib.sha256(seed.encode()).hexdigest()
    canvas_seed = int(h[8:16], 16) % 2**31
    audio_seed = int(h[16:24], 16) % 2**31
    prob = 0
    while _fp_seen(dev["id"], canvas_seed) and prob < 50:
        canvas_seed = (canvas_seed * 1103515245 + 12345) % 2**31
        prob += 1

    return {
        "id": seed,
        "seed": seed,
        "target_nr": target_nr,
        "device": dev,
        "cc": market["cc"],
        "tz": market["tz"],
        "locale": market["locale"],
        "lang": market["lang"],
        "name": _pick_name(market["lang"], rnd, bn),
        "canvas_seed": canvas_seed,
        "audio_seed": audio_seed,
        "viewport": (dev["screen"][0],
                     dev["screen"][1] - rnd.choice([0, 40, 56, 80])),
        "ua": None,
        "email": None,
        "email_domain": None,
        "canvas_hash": None,
        "ip": None,
    }


def restore(row, market):
    """Odtwarza tożsamość z bazy, żeby wrócić na to samo konto po dniach."""
    seed = row["seed"]
    rnd = _rnd_for(seed)
    dev = devices.build(rnd)
    h = hashlib.sha256(seed.encode()).hexdigest()
    cs = row["canvas_seed"]
    if cs is None:
        cs = int(h[8:16], 16) % 2**31
    vp = (dev["screen"][0], dev["screen"][1] - 40)
    surowy = row["viewport"] or ""
    if "x" in surowy:
        try:
            w, hh = surowy.lower().split("x", 1)
            vp = (int(w), int(hh))
        except Exception:
            pass
    return {
        "id": seed,
        "seed": seed,
        "target_nr": row["target_nr"],
        "device": dev,
        "cc": market["cc"],
        "tz": market["tz"],
        "locale": market["locale"],
        "lang": market["lang"],
        "name": row["name"] if "name" in row.keys() else "",
        "canvas_seed": cs,
        "audio_seed": int(h[16:24], 16) % 2**31,
        "viewport": vp,
        "ua": None,
        "email": row["email"],
        "email_domain": row["email_domain"],
        "canvas_hash": row["canvas_hash"],
        "ip": None,
        "mail_kind": "pool",
    }
