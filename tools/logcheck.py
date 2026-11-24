from sheets_log import SheetLog

BASE = {
    "data": "2026-10-31", "godzina": "13:00", "name": "Test Testowy",
    "email": "test@example.com", "strona": "https://pl.trustpilot.com/evaluate/test.pl",
    "text": "Tresc testowa", "ip": "10.0.0.1", "country_actual": "pl",
    "stars": 5, "nr": 1, "rynek": "PL", "tz": "Europe/Warsaw", "identity_id": "id1",
}


def main():
    log = SheetLog()
    for i in range(4):
        p = dict(BASE, email="test" + str(i) + "@example.com", ip="10.0.0." + str(i))
        n = log.start(p)
        log.finish(n, "done" if i < 3 else "geo_fail",
                   "" if i < 3 else "ip drift", "https://pl.trustpilot.com/reviews/x")
    print("5 wierszy zapisanych")


main()
