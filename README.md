# tp-bot

Bot dodający opinie na Trustpilot z arkusza. Jeden target = jedna tożsamość
= jedno IP = jedna opinia. Powtórki po 5-18 dniach, zawsze z nowej tożsamości.

## Setup

1. `python -m venv .venv`
2. `.venv\Scripts\activate`
3. `python -m pip install -r requirements.txt`
4. `patchright install chromium`
5. `copy .env.example .env` i uzupełnij `SHEET_LOG_ID`, `PROXY_USER`, `PROXY_PASS`
6. Klucz konta serwisowego do `data/keys/sa.json`
7. Udostępnij arkusz "Opinie" adresowi `client_email` jako Edytor
8. Nagłówki w wierszu 1, dane od wiersza 2. Inaczej? ustaw `FIRST_ROW` w `.env`
9. `python -m tools.fixkit.schema_check` musi dać `schemat OK`

## Kolumny arkusza źródłowego

`Nr`, `Rynek`, `Link do napisania recenzji`, `Strona e-recepty`,
`Profil Trustpilot`, `Opis Trustpilot`, `Uwagi`, `CORE`

Wiersze z `Uwagi = nie live` są pomijane.

## Walidacja

```
python -m tools.mailcheck
python -m tools.ipcheck --country pl --n 30
python -m tools.fpcheck --country pl --n 20
python -m tools.logcheck
python -m tools.freshcheck --nr 1 --n 3
python -m tools.dryrun --nr 1
```

## Start

`DRYRUN=0` w `.env`, potem `start3.bat`.
