from datetime import UTC, datetime, timedelta

from app.db import SessionLocal
from app.models import CheckIn
from app.routers import checkins


def student(client, login, email, name):
    headers = login(email)
    client.patch("/me", headers=headers, json={"display_name": name})
    return headers, client.get("/me", headers=headers).json()["id"]


def test_campus_sees_your_check_in(client, login):
    alice, _ = student(client, login, "alice@uci.edu", "Alice")
    bob, _ = student(client, login, "bob@uci.edu", "Bob")
    r = client.put("/checkins/me", headers=alice, json={"minutes": 60, "place": " Library "})
    assert r.status_code == 200
    assert r.json()["place"] == "Library"

    [other] = client.get("/checkins", headers=bob).json()["others"]
    assert (other["profile"]["display_name"], other["place"], other["waved"]) == (
        "Alice",
        "Library",
        False,
    )
    mine = client.get("/checkins", headers=alice).json()
    assert mine["mine"]["place"] == "Library"
    assert mine["others"] == []


def test_other_campuses_and_blocked_students_dont_see_it(client, login):
    alice, alice_id = student(client, login, "alice@uci.edu", "Alice")
    bob, _ = student(client, login, "bob@uci.edu", "Bob")
    riv, _ = student(client, login, "riv@ucr.edu", "Riv")
    client.put("/checkins/me", headers=alice, json={"minutes": 60})

    assert client.get("/checkins", headers=riv).json()["others"] == []
    client.post(f"/users/{alice_id}/block", headers=bob)
    assert client.get("/checkins", headers=bob).json()["others"] == []


def test_check_in_again_replaces_and_end_removes(client, login):
    alice, _ = student(client, login, "alice@uci.edu", "Alice")
    bob, _ = student(client, login, "bob@uci.edu", "Bob")
    client.put("/checkins/me", headers=alice, json={"minutes": 30, "place": "Library"})
    client.put("/checkins/me", headers=alice, json={"minutes": 90, "place": "Student Center"})
    [other] = client.get("/checkins", headers=bob).json()["others"]
    assert other["place"] == "Student Center"

    assert client.delete("/checkins/me", headers=alice).status_code == 204
    assert client.get("/checkins", headers=bob).json()["others"] == []
    assert client.delete("/checkins/me", headers=alice).status_code == 204


def test_expired_check_ins_disappear(client, login):
    alice, alice_id = student(client, login, "alice@uci.edu", "Alice")
    bob, _ = student(client, login, "bob@uci.edu", "Bob")
    client.put("/checkins/me", headers=alice, json={"minutes": 60})
    with SessionLocal() as db:
        db.get(CheckIn, alice_id).until = datetime.now(UTC) - timedelta(minutes=1)
        db.commit()

    assert client.get("/checkins", headers=bob).json()["others"] == []
    assert client.get("/checkins", headers=alice).json()["mine"] is None


def test_minutes_and_place_are_checked(client, login):
    alice, _ = student(client, login, "alice@uci.edu", "Alice")
    for minutes in [10, 241]:
        r = client.put("/checkins/me", headers=alice, json={"minutes": minutes})
        assert r.status_code == 422
    r = client.put("/checkins/me", headers=alice, json={"minutes": 30, "place": "x" * 61})
    assert r.status_code == 422
    r = client.put("/checkins/me", headers=alice, json={"minutes": 30, "place": "   "})
    assert r.json()["place"] is None


def test_check_ins_end_at_midnight(client, login, monkeypatch):
    monkeypatch.setattr(checkins, "_now", lambda: datetime(2026, 11, 13, 7, 30, tzinfo=UTC))
    alice, _ = student(client, login, "alice@uci.edu", "Alice")
    r = client.put("/checkins/me", headers=alice, json={"minutes": 120})
    assert r.json()["until"].startswith("2026-11-13T08:00:00")


def test_waved_shows_on_check_ins(client, login):
    alice, alice_id = student(client, login, "alice@uci.edu", "Alice")
    bob, _ = student(client, login, "bob@uci.edu", "Bob")
    client.put("/checkins/me", headers=alice, json={"minutes": 60})
    client.post(f"/waves/{alice_id}", headers=bob)
    assert client.get("/checkins", headers=bob).json()["others"][0]["waved"] is True
