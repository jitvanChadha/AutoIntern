import datetime as dt

import remote_boards as rb

REMOTEOK = [{"legal": "notice"},
            {"position": "Security Intern", "company": "Acme", "location": "Worldwide", "url": "https://remoteok.com/j/1",
             "date": "2026-12-18T10:00:00+00:00", "tags": ["security", "python"], "description": "<p>Help our SOC</p>"},
            {"position": "Software Engineering Intern", "company": "USCo", "location": "United States",
             "url": "https://remoteok.com/j/2", "date": "2026-12-18T10:00:00+00:00", "tags": []},
            {"position": "Internal Tools Engineer", "company": "Acme", "location": "Worldwide",
             "url": "https://remoteok.com/j/3", "date": "2026-12-18T10:00:00+00:00", "tags": []}]
JOBICY = {"jobs": [{"jobTitle": "Compliance Engineer Intern", "companyName": "CertiK", "jobGeo": "APAC,  Europe",
                    "url": "https://jobicy.com/jobs/1", "pubDate": "2026-12-16 09:00:00", "jobExcerpt": "GRC"},
                   {"jobTitle": "Data Intern", "companyName": "EUCo", "jobGeo": "Germany", "url": "https://jobicy.com/jobs/2",
                    "pubDate": "2026-12-16 09:00:00"}]}
HIMALAYAS = {"jobs": [{"title": "Trainee Security Analyst", "companyName": "ProArch", "locationRestrictions": ["India"],
                       "applicationLink": "https://himalayas.app/j/1", "pubDate": 1797713161, "excerpt": "SOC"},
                      {"title": "Data Analyst Intern", "companyName": "Any", "locationRestrictions": [],
                       "applicationLink": "https://himalayas.app/j/2", "pubDate": 1797713161}]}


def test_remoteok_keeps_open_internships_only():
    got = rb.parse_remoteok(REMOTEOK)
    assert [(j["company"], j["title"]) for j in got] == [("Acme", "Security Intern")]
    j = got[0]
    assert j["location"] == "Remote (Worldwide)" and j["source"] == "Remote board (RemoteOK)"
    assert j["posted_on"] == dt.date(2026, 12, 18) and "security" in j["skills"] and j["url"] == "https://remoteok.com/j/1"
    assert j["stipend"] == "Not stated - confirm" and j["min"] is None


def test_jobicy_keeps_apac_and_drops_country_locked():
    got = rb.parse_jobicy(JOBICY)
    assert [(j["company"], j["location"]) for j in got] == [("CertiK", "Remote (APAC, Europe)")]


def test_himalayas_india_or_no_restriction():
    got = rb.parse_himalayas(HIMALAYAS)
    assert [j["company"] for j in got] == ["ProArch", "Any"]
    assert got[1]["location"] == "Remote (Worldwide)"


def test_internships_merges_dedupes_and_survives_a_dead_board():
    def fetch_json(url):
        if "remoteok" in url:
            return REMOTEOK
        if "jobicy" in url:
            return JOBICY
        if "himalayas" in url:
            raise OSError("down")
    got = rb.internships(fetch_json=fetch_json)
    assert sorted(j["company"] for j in got) == ["Acme", "CertiK"]
