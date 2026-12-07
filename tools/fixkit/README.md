# fixkit — grudzień 2026

Kolejność jest istotna. Każdy krok jest idempotentny i przerywa się,
jeśli nie znajdzie bloku do podmiany.

Przed startem: `git add -A && git commit -m "przed fixkit"`.
Rollback: `git reset --hard HEAD` (albo do commita wyżej).

0. 00_db.py          — schemat: verify_queue, mail_store, kolumny, indeksy
1. 01_db_flow.py     — bank/seen, cap po potwierdzeniu, harmonogram tygodniowy, warm-fresh
2. 02_config.py      — nowe parametry, koniec z zaszytym proxy
3. 03_outbox.py      — kolejka bez blokowania pętli, idempotencja, created_at
4. 04_orchestrator.py— verify_add w obu ścieżkach, profil do potwierdzenia
5. 05_scheduler.py   — ramp, timeout, alarm GB
6. 06_content.py     — n-gramy globalne, dlugosci, tytuly, gwiazdki od profilu
7. 07_devices.py     — arch/model/osv/fonty per bundle
8. 08_fp_inject.py   — UA-CH, fonty, limity GL
9. 09_ip_pool.py     — reputacja IP, mobile, okno ASN
10. 10_browser.py    — jedno wstrzykniecie, pisanie z opoznieniem, dwell, czytanie opinii
11. 11_mailbox.py    — trwale dane skrzynki, live_mailboxes, release po sukcesie
12. 12_verify.py     — potwierdzanie takze dla mail.tm, ten sam kraj, retry
13. 13_check.py      — pending != deleted, pozne rechecki, scisla widocznosc
14. 14_watch.py      — mail_store jako zrodlo
15. 15_sheets.py     — statusy verify_request/confirmed
16. 16_ops.py        — logi rotowane, licznik GB, archiwum build.py, .env.example

Po wszystkim: `python -m tools.fixkit.schema_check` i `python -m tools.dryrun --nr 1`.