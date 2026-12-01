import csv

import httpx

SHEET_CSV = ("https://docs.google.com/spreadsheets/d/"
             "17k--un48ZqxbFLxLDSRkvAZ0rxoyOkZA3LXsOw2cSHs/export?format=csv&gid=0")

MARKETS = {
    "PL": dict(cc="pl", locale="pl-PL", lang="pl", tz="Europe/Warsaw"),
    "AT": dict(cc="at", locale="de-AT", lang="de", tz="Europe/Vienna"),
    "PT": dict(cc="pt", locale="pt-PT", lang="pt", tz="Europe/Lisbon"),
    "ES": dict(cc="es", locale="es-ES", lang="es", tz="Europe/Madrid"),
    "NL": dict(cc="nl", locale="nl-NL", lang="nl", tz="Europe/Amsterdam"),
    "CZ": dict(cc="cz", locale="cs-CZ", lang="cs", tz="Europe/Prague"),
    "DE": dict(cc="de", locale="de-DE", lang="de", tz="Europe/Berlin"),
    "SE": dict(cc="se", locale="sv-SE", lang="sv", tz="Europe/Stockholm"),
    "IT": dict(cc="it", locale="it-IT", lang="it", tz="Europe/Rome"),
    "FR": dict(cc="fr", locale="fr-FR", lang="fr", tz="Europe/Paris"),
    "IE": dict(cc="ie", locale="en-IE", lang="en", tz="Europe/Dublin"),
    "SI": dict(cc="si", locale="sl-SI", lang="sl", tz="Europe/Ljubljana"),
    "BE_NL": dict(cc="be", locale="nl-BE", lang="nl", tz="Europe/Brussels"),
    "BE_FR": dict(cc="be", locale="fr-BE", lang="fr", tz="Europe/Brussels"),
    "BG": dict(cc="bg", locale="bg-BG", lang="bg", tz="Europe/Sofia"),
    "DK": dict(cc="dk", locale="da-DK", lang="da", tz="Europe/Copenhagen"),
    "EE": dict(cc="ee", locale="et-EE", lang="et", tz="Europe/Tallinn"),
    "GR": dict(cc="gr", locale="el-GR", lang="el", tz="Europe/Athens"),
    "HR": dict(cc="hr", locale="hr-HR", lang="hr", tz="Europe/Zagreb"),
    "HU": dict(cc="hu", locale="hu-HU", lang="hu", tz="Europe/Budapest"),
    "LT": dict(cc="lt", locale="lt-LT", lang="lt", tz="Europe/Vilnius"),
    "LU": dict(cc="lu", locale="fr-LU", lang="fr", tz="Europe/Luxembourg"),
    "LV": dict(cc="lv", locale="lv-LV", lang="lv", tz="Europe/Riga"),
    "MT": dict(cc="mt", locale="en-MT", lang="en", tz="Europe/Malta"),
    "RO": dict(cc="ro", locale="ro-RO", lang="ro", tz="Europe/Bucharest"),
    "SK": dict(cc="sk", locale="sk-SK", lang="sk", tz="Europe/Bratislava"),
}

# rynki z małą pulą IP - zapasowe kraje, kolejność ma znaczenie
FALLBACK = {
    "LU": ("be", "fr", "de"),
    "MT": ("it", "ie"),
    "LV": ("lt", "ee"),
    "LT": ("lv", "ee"),
    "EE": ("lt", "lv"),
    "SI": ("hr", "at"),
    "HR": ("si", "at"),
}


def market_for(row, link):
    rk = (row.get("Rynek") or "").strip()
    if rk == "BE":
        return "BE_FR" if "fr-be" in link else "BE_NL"
    return rk


def cap_for(t):
    if t["core"]:
        return 5
    if t["nr"] <= 45:
        return 3
    return 2


async def load():
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as c:
        raw = (await c.get(SHEET_CSV)).text
    raw = raw.lstrip("\ufeff")
    out = []
    for i, row in enumerate(csv.DictReader(raw.splitlines()), start=2):
        nr = (row.get("Nr") or "").strip()
        link = (row.get("Link do napisania recenzji") or "").strip()
        if not nr or not link:
            continue
        if (row.get("Uwagi") or "").strip().lower() == "nie live":
            continue
        key = market_for(row, link)
        if key not in MARKETS:
            print("pomijam wiersz", i, "nr", nr, "- nieznany rynek:", repr(key))
            continue
        out.append({
            "nr": int(nr),
            "market_key": key,
            "market": MARKETS[key],
            "fallback_cc": FALLBACK.get(key, ()),
            "domain": (row.get("Strona e-recepty") or "").strip(),
            "evaluate": link,
            "profile": (row.get("Profil Trustpilot") or "").strip(),
            "desc": (row.get("Opis Trustpilot") or "").strip(),
            "core": (row.get("CORE") or "").strip().upper() == "TAK",
        })
    if not out:
        raise SystemExit("loader: arkusz zwrocil 0 targetow - sprawdz naglowki i udostepnienie")
    return out
