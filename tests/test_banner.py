from datetime import time
from types import SimpleNamespace

import httpx
import pytest

from app import anteater, banner
from app.anteater import CourseNotFound
from app.banner import QUARTER_CODES, SEMESTER_CODES, banner_term, parse_details, parse_meetings
from app.routers.schedule import FETCHERS, get_fetcher

MEETINGS = {
    "fmt": [
        {
            "meetingTime": {
                "beginTime": "1530",
                "endTime": "1650",
                "monday": True,
                "tuesday": False,
                "wednesday": True,
                "thursday": False,
                "friday": False,
                "saturday": False,
                "sunday": False,
                "buildingDescription": "Winston Chung Hall",
                "room": "138",
            }
        },
        {
            "meetingTime": {
                "beginTime": None,
                "endTime": None,
                "monday": False,
                "tuesday": False,
                "wednesday": False,
                "thursday": False,
                "friday": False,
                "saturday": False,
                "sunday": False,
                "buildingDescription": None,
                "room": None,
            }
        },
    ]
}

ucr = FETCHERS["ucr"]

DETAILS = """
<span id="subject">Computer Science</span>
<span id="courseNumber" style="display:none;">010A</span>
<span id="courseTitle">INTRO TO CS &amp; ENGINEERING</span>
"""


@pytest.mark.parametrize(
    ("term", "codes", "code"),
    [
        ("2026-fall", QUARTER_CODES, "202640"),
        ("2027-winter", QUARTER_CODES, "202710"),
        ("2027-spring", QUARTER_CODES, "202720"),
        ("2026-fall", SEMESTER_CODES, "202630"),
        ("2027-spring", SEMESTER_CODES, "202710"),
    ],
)
def test_banner_term(term, codes, code):
    assert banner_term(term, codes) == code


def test_parse_meetings_expands_days_and_skips_online():
    meetings = parse_meetings(MEETINGS)
    assert [m.weekday for m in meetings] == [0, 2]
    assert meetings[0].start_time == time(15, 30)
    assert meetings[0].end_time == time(16, 50)
    assert meetings[0].location == "Winston Chung Hall 138"


def test_parse_details():
    assert parse_details(DETAILS) == ("Computer Science", "010A", "INTRO TO CS & ENGINEERING")


def fake_http(monkeypatch, details_status=200):
    request = httpx.Request("GET", "https://example.test")

    def post(url, **kwargs):
        return httpx.Response(details_status, text=DETAILS, request=request)

    def get(url, **kwargs):
        if url.endswith("get_subject"):
            return httpx.Response(
                200, json=[{"code": "CS", "description": "Computer Science"}], request=request
            )
        return httpx.Response(200, json=MEETINGS, request=request)

    monkeypatch.setattr(banner.httpx, "post", post)
    monkeypatch.setattr(banner.httpx, "get", get)


def test_fetch_section(monkeypatch):
    fake_http(monkeypatch)
    section = ucr("2026-fall", "30919")
    assert (section.dept, section.number) == ("CS", "010A")
    assert len(section.meetings) == 2


def test_unknown_crn(monkeypatch):
    fake_http(monkeypatch, details_status=500)
    with pytest.raises(CourseNotFound):
        ucr("2026-fall", "99999")


def test_each_campus_gets_its_own_lookup():

    def user(slug):
        return SimpleNamespace(campus=SimpleNamespace(slug=slug))

    assert get_fetcher(user("uci")) is anteater.fetch_section
    assert get_fetcher(user("ucr")).keywords["base_url"] == banner.UCR_URL
    assert get_fetcher(user("ucm")).keywords["base_url"] == banner.UCM_URL


def test_me_includes_the_campus(client, login):
    alice = login("alice@uci.edu")
    assert client.get("/me", headers=alice).json()["campus"] == {"slug": "uci", "name": "UC Irvine"}


def test_campuses_never_see_each_other(client, login):
    uci = login("alice@uci.edu")
    ucr = login("bob@ucr.edu")
    for headers, name in [(uci, "Alice"), (ucr, "Bob")]:
        client.patch("/me", headers=headers, json={"display_name": name})
        client.post("/schedule/courses", headers=headers, json={"course_code": "34000"})
        client.post("/schedule/courses", headers=headers, json={"course_code": "44000"})

    bob_id = client.get("/me", headers=ucr).json()["id"]
    assert client.get("/matches?weekday=0", headers=uci).json() == []
    assert client.get(f"/users/{bob_id}", headers=uci).status_code == 404


def test_subjects_with_an_ampersand_get_their_code(monkeypatch):
    request = httpx.Request("GET", "https://example.test")
    details = DETAILS.replace("Computer Science<", "Computer Science &amp; Engineering<")

    def post(url, **kwargs):
        return httpx.Response(200, text=details, request=request)

    def get(url, **kwargs):
        if url.endswith("get_subject"):
            subject = {"code": "CSE", "description": "Computer Science &amp; Engineering"}
            return httpx.Response(200, json=[subject], request=request)
        return httpx.Response(200, json=MEETINGS, request=request)

    monkeypatch.setattr(banner.httpx, "post", post)
    monkeypatch.setattr(banner.httpx, "get", get)
    assert ucr("2026-fall", "30919").dept == "CSE"


def test_three_campuses_stay_apart(client, login):
    students = [login(e) for e in ["alice@uci.edu", "bob@ucr.edu", "cam@ucmerced.edu"]]
    for headers, name in zip(students, ["Alice", "Bob", "Cam"], strict=True):
        client.patch("/me", headers=headers, json={"display_name": name})
        client.post("/schedule/courses", headers=headers, json={"course_code": "34000"})
        client.post("/schedule/courses", headers=headers, json={"course_code": "44000"})

    for headers in students:
        assert client.get("/matches?weekday=0", headers=headers).json() == []
    assert client.get("/me", headers=students[2]).json()["campus"]["slug"] == "ucm"
