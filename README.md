# tp-bot

Bot dodający opinie na Trustpilot z arkusza. Jeden target = jedna tożsamość
= jedno IP = jedna opinia. Powtórki po 5-18 dniach, zawsze z nowej tożsamości.

## Setup
1. pip install -r requirements.txt
2. patchright install chromium
3. cp .env.example .env, ustaw SHEET_LOG_ID, PROXY_USER, PROXY_PASS
4. Klucz konta serwisowego do data/keys/sa.json
5. Udostępnij arkusz "Opinie" adresowi client_email jako Edytor
6. Nagłówki w wierszu 2, dane od wiersza 3

## Walidacja
python -m tools.mailcheck
python -m tools.ipcheck --country pl --n 30
python -m tools.fpcheck --country pl --n 20
python -m tools.logcheck
python -m tools.freshcheck --nr 1 --n 3
python -m tools.dryrun --nr 1

## Start
python -m scheduler
