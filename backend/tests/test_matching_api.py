import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.enums import ItemStatus
from app.models import Item
from tests.helpers import make_found, make_lost_in_review, report_id


def approve(client, auth, code):
    rid = report_id(client, auth, code)
    r = client.post(f"/api/admin/reports/{rid}/approve", headers=auth)
    assert r.status_code == 200
    return rid


def matches(client, auth, **params):
    return client.get("/api/admin/matches", params=params, headers=auth).json()


@pytest.mark.parametrize("lost_first", [True, False])
def test_match_created_whichever_report_is_approved_last(client, mailer, auth, lost_first):
    lost = make_lost_in_review(client, mailer)
    found = make_found(client)
    first, second = (lost, found) if lost_first else (found, lost)
    approve(client, auth, first)
    assert matches(client, auth)["total"] == 0
    approve(client, auth, second)
    page = matches(client, auth)
    assert page["total"] == 1
    m = page["items"][0]
    assert m["status"] == "SUGGESTED" and m["score"] >= 50
    assert m["lost"]["tracking_code"] == lost and m["found"]["tracking_code"] == found
    assert "item_name" in m["breakdown"]


def test_unapproved_reports_are_not_matched(client, mailer, auth):
    make_lost_in_review(client, mailer)
    make_found(client)
    assert matches(client, auth)["total"] == 0


def test_low_score_pairs_not_suggested(client, mailer, auth):
    lost = make_lost_in_review(client, mailer)
    found = make_found(client, item_name="Laptop charger", category_id="1", color="Silver", brand="Dell",
                       location="Hostel Block C", description="usb c")
    approve(client, auth, lost)
    approve(client, auth, found)
    assert matches(client, auth)["total"] == 0


def test_confirm_updates_states_notifies_and_dismisses_competitors(client, mailer, engine, auth):
    lost = make_lost_in_review(client, mailer, reporter_email="owner@example.com")
    good = make_found(client)
    weaker = make_found(client, item_name="Brown wallet", color="Brown", brand="Nike",
                        description="Small brown wallet")
    approve(client, auth, good)
    approve(client, auth, weaker)
    approve(client, auth, lost)
    page = matches(client, auth)
    assert page["total"] == 2 and page["items"][0]["score"] >= page["items"][1]["score"]
    best, other = page["items"]

    r = client.post(f"/api/admin/matches/{best['id']}/confirm", headers=auth)
    assert r.status_code == 200 and r.json()["status"] == "CONFIRMED"
    assert client.get(f"/api/reports/track/{lost}").json()["status"] == "MATCHED"
    with Session(engine) as s:
        statuses = {i.status for i in s.scalars(select(Item))}
        assert ItemStatus.MATCHED in statuses
    assert client.get(f"/api/admin/matches/{other['id']}", headers=auth).json()["status"] == "DISMISSED"
    assert mailer.sent[-1][0] == "owner@example.com" and "match" in mailer.sent[-1][1].lower()

    assert client.post(f"/api/admin/matches/{best['id']}/confirm", headers=auth).status_code == 409
    assert client.post(f"/api/admin/matches/{other['id']}/confirm", headers=auth).status_code == 409


def test_dismiss_requires_reason_and_stays_dismissed_after_rescan(client, mailer, auth):
    lost, found = make_lost_in_review(client, mailer), make_found(client)
    approve(client, auth, lost)
    approve(client, auth, found)
    mid = matches(client, auth)["items"][0]["id"]
    assert client.post(f"/api/admin/matches/{mid}/dismiss", json={"reason": "no"}, headers=auth).status_code == 422
    ok = client.post(f"/api/admin/matches/{mid}/dismiss", json={"reason": "Different wallet"}, headers=auth)
    assert ok.json()["status"] == "DISMISSED"
    assert client.post("/api/admin/matches/rescan", headers=auth).json()["created"] == 0
    assert matches(client, auth, status="SUGGESTED")["total"] == 0


def test_rescan_after_threshold_change_is_idempotent(client, mailer, auth, monkeypatch):
    monkeypatch.setenv("MATCH_THRESHOLD", "101")  # impossible: nothing is auto-matched
    get_settings.cache_clear()
    lost, found = make_lost_in_review(client, mailer), make_found(client)
    approve(client, auth, lost)
    approve(client, auth, found)
    assert matches(client, auth)["total"] == 0

    monkeypatch.setenv("MATCH_THRESHOLD", "50")
    get_settings.cache_clear()
    assert client.post("/api/admin/matches/rescan", headers=auth).json()["created"] == 1
    assert client.post("/api/admin/matches/rescan", headers=auth).json()["created"] == 0


def test_matches_for_report_and_audit(client, mailer, auth):
    lost, found = make_lost_in_review(client, mailer), make_found(client)
    lid = approve(client, auth, lost)
    approve(client, auth, found)
    assert len(client.get(f"/api/admin/reports/{lid}/matches", headers=auth).json()) == 1
    actions = [i["action"] for i in client.get("/api/admin/audit-logs", headers=auth).json()["items"]]
    assert "MATCHES_SUGGESTED" in actions


def test_match_endpoints_require_auth(client, admin):
    assert client.get("/api/admin/matches").status_code == 401
    assert client.post("/api/admin/matches/1/confirm").status_code == 401
    assert client.post("/api/admin/matches/rescan").status_code == 401
