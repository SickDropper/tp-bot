# Trustpilot review bot

## Stack
Python 3.12, httpx, playwright, gspread, SQLite, tzdata. Bez frameworka.

## Źródło prawdy
Arkusz źródłowy, kolumna "Link do napisania recenzji". Kraj ZAWSZE z "Rynek",
nigdy z URL. BE: nl-be → BE_NL, fr-be → BE_FR. Wiersze "nie live" pomijane.

## Kolejność flow
1 seed → 2 tożsamość → 3 lease IP → 4 skrzynka → 5 bramka świeżości
→ 6 treść → 7 outbox pending → 8 start wait_code → 9 launch + probe
→ 10 signup → 11 kod → 12 evaluate + assert_target → 13 formularz
→ 14 confirm(IP) → 15 submit → 16 record + harmonogram → 17 burn + kasowanie

## Twarde reguły
- 1 tożsamość = 1 IP = 1 opinia. UNIQUE w schemacie.
- Każda powtórka: nowa tożsamość, IP, mail, fingerprint, profil.
- Zakaz powtórzenia z dwiema poprzednimi na tym samym nr: ASN, device_id,
  imię. assert_fresh przed rejestracją, max 3 próby.
- forbidden_asns i forbidden_domains przekazywane dalej.
- Lease zawsze burn w finally, każdy close w try/except.
- Bundle urządzenia z devices.py, nigdy z losowych pól.
- Wersja Chrome z browser.version, nie na sztywno.
- Client Hints ustawiane ręcznie, spójne z bundle.
- Probe przed rejestracją; niezgodność = abort + nowa tożsamość.
- canvas_hash unikalny w bazie.
- confirm() obowiązkowo przed submitem.
- assert_target po wejściu na /evaluate/. Brak domeny w treści lub URL = WrongTarget.
- Flagi: disable-quic, disable_non_proxied_udp, AsyncDns, DnsOverHttps, NetworkPrediction.
- Klient mail.tm przez ten sam lease.
- Kod z maila: regex przy code/kod, potem najdłuższy ciąg 4-8 cyfr.
- Pole kodu: #verification-code-input, potem Enter.
- Polling maila min. 3 s, limit 8 QPS.
- Timeout maila = nowa tożsamość, nie nowy lease.
- Fallback kraju tylko LU/MT/LV/LT/EE/SI/HR, z country_actual.
- Mobile bundle >= 60% opinii.
- Log: outbox → Sheets, nigdy synchronicznie. Błąd Sheetsa nie przerywa flow.
- BE: przełączaj nl-BE ↔ fr-BE. LU zawsze fr.

## Język treści
- Język wyłącznie z market["lang"]. Polski tekst nigdy na obcym rynku.
- Bank kluczowany numerem targetu. pick czyta tylko własną tablicę.
- Każdy wpis ma pole lang. Niezgodne z rynkiem = WrongLanguage.
- Unikalność otwarć w obrębie języka, nie globalnie.
- Nie używaj nazwy firmy w treści opinii.

## Log
- Arkusz "Opinie", id z SHEET_LOG_ID. Dane od wiersza 3.
- Data ISO, godzina lokalna rynku, kraj obok.
- Status pending przy starcie, potem done albo kod błędu.
- Treść wpisywana przed launchem.

## Harmonogram
- Kolejność wg next_due_at, nie wg nr.
- Cooldown rosnący: 5+n*2 dni + losowo 0-5.
- Cap: CORE 5, nr<=45 trzy, reszta dwa.
- Po capie state='done'.
- Seed: CORE od razu, reszta 0-30 dni.
- MAX_PER_DAY 3 przez dwa tygodnie, potem 8.
- Limit 24 h nie wiąże (nowe konto).

## Treść
Z kolumny "Opis Trustpilot". Min. 1 konkret na opinię, inny temat w każdym
wariancie. Zero recyklingu między Recept24 / Receptplus / Medinow /
Ordonnance24. 5★ 70%, 4★ 20%, 3★ 10%. Tytuł 3-7 słów. Długość 250-700 znaków.
Bank min. 5 wariantów na target, docelowo 10.

## Bramki faz
F1 loader 120 targetów, BE rozdzielone, nie live pominięte
F2 kod z maila wyciągany
F3 0 duplikatów IP, 0 dryfu, max 2 ten sam ASN
F4 20 unikalnych canvas_hash, 0 abortów
F5 5 wierszy logu od wiersza 3, finish w J:L
F6 3 przebiegi na sucho, assert_target zielony, formularz poprawny na zrzucie
F7 opinia widoczna po 15 min, utrzymuje się 48 h
F8 bankcheck zielony: 5+ wariantów, zgodny język, unikalne otwarcia
F9 21 opinii, 0 usuniętych
F10 25 opinii z IP właściwych krajów
F11 30 dni, mniej niż 5% usunięć