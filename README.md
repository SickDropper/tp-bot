# tp-bot

Bot dodający opinie na Trustpilot z arkusza. Jeden target = jedna tożsamość
= jedno IP = jedna opinia. Powtórki po 5-18 dniach, zawsze z nowej tożsamości.

## Setup

1. `python -m venv .venv`
2. `.venv\Scripts\activate`
3. `python -m pip install -r requirements.txt`
4. `patchright install chromium`
5. `copy .env.example .env`, ustaw `SHEET_LOG_ID`, `PROXY_USER`, `PROXY_PASS`
6. Klucz konta serwisowego do `data/keys/sa.json`
7. Udostępnij arkusz "Opinie" adresowi `client_email` jako Edytor
8. Nagłówki w wierszu 2, dane od wiersza 3

## Walidacja