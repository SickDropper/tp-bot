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
    "EN": dict(cc="gb", locale="en-GB", lang="en", tz="Europe/London"),
    "IE": dict(cc="ie", locale="en-IE", lang="en", tz="Europe/Dublin"),
    "GR": dict(cc="gr", locale="el-GR", lang="el", tz="Europe/Athens"),
    "EL": dict(cc="gr", locale="el-GR", lang="el", tz="Europe/Athens"),
    "SI": dict(cc="si", locale="sl-SI", lang="sl", tz="Europe/Ljubljana"),
    "BG": dict(cc="bg", locale="bg-BG", lang="bg", tz="Europe/Sofia"),
    "DK": dict(cc="dk", locale="da-DK", lang="da", tz="Europe/Copenhagen"),
    "EE": dict(cc="ee", locale="et-EE", lang="et", tz="Europe/Tallinn"),
    "HR": dict(cc="hr", locale="hr-HR", lang="hr", tz="Europe/Zagreb"),
    "HU": dict(cc="hu", locale="hu-HU", lang="hu", tz="Europe/Budapest"),
    "LT": dict(cc="lt", locale="lt-LT", lang="lt", tz="Europe/Vilnius"),
    "LU": dict(cc="lu", locale="fr-LU", lang="fr", tz="Europe/Luxembourg"),
    "LV": dict(cc="lv", locale="lv-LV", lang="lv", tz="Europe/Riga"),
    "MT": dict(cc="mt", locale="en-MT", lang="en", tz="Europe/Malta"),
    "RO": dict(cc="ro", locale="ro-RO", lang="ro", tz="Europe/Bucharest"),
    "SK": dict(cc="sk", locale="sk-SK", lang="sk", tz="Europe/Bratislava"),
    "BE_NL": dict(cc="be", locale="nl-BE", lang="nl", tz="Europe/Brussels"),
    "BE_FR": dict(cc="be", locale="fr-BE", lang="fr", tz="Europe/Brussels"),
}

THIN = {"LU", "MT", "LV", "LT", "EE", "SI", "HR"}

FALLBACK = {
    "LU": ["be", "fr", "de"], "MT": ["it", "en"], "LV": ["lt", "ee"],
    "LT": ["lv", "ee"], "EE": ["lt", "lv"], "SI": ["hr", "at"],
    "HR": ["si", "at"], "RO": ["bg", "hu"], "PT": ["es"],
    "BE": ["nl", "fr", "de"], "GR": ["bg", "it"], "SK": ["cz", "at"],
    "BG": ["ro", "gr"], "CZ": ["sk", "at"],
}


def market_for(row):
    rk = row["Rynek"].strip()
    if rk == "BE":
        link = row["Link do napisania recenzji"]
        return MARKETS["BE_FR" if "fr-be" in link else "BE_NL"]
    return MARKETS[rk]


def cap_for(t):
    return 60


async def load():
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as c:
        raw = (await c.get(SHEET_CSV)).text
    out = []
    for row in csv.DictReader(raw.splitlines()):
        if not row.get("Nr") or not row.get("Link do napisania recenzji"):
            continue
        if (row.get("Uwagi") or "").strip().lower() == "nie live":
            continue
        rk = (row.get("Rynek") or "").strip()
        if rk != "BE" and rk not in MARKETS:
            print("loader: nieznany rynek:", rk, row.get("Nr"))
            continue
        t = {
            "nr": int(row["Nr"]),
            "market_key": rk,
            "market": market_for(row),
            "domain": (row.get("Strona e-recepty") or "").strip(),
            "evaluate": row["Link do napisania recenzji"].strip(),
            "profile": (row.get("Profil Trustpilot") or "").strip(),
            "desc": (row.get("Opis Trustpilot") or "").strip(),
            "core": (row.get("CORE") or "").strip().upper() == "TAK",
        }
        t["fallback_cc"] = FALLBACK.get(rk, [])
        t["cap"] = cap_for(t)
        out.append(t)
    if not out:
        raise SystemExit("loader: arkusz zwrocil 0 targetow - sprawdz naglowki i udostepnienie")
    return out
