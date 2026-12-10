from sqlalchemy import select
from sqlalchemy.orm import Session

from app.enums import ItemStatus
from app.models import Item
from tests.conftest import ADMIN_PASSWORD
from tests.helpers import make_found, make_lost_in_review, make_lost_unverified, report_id


# ---------- auth ----------
def test_login_me_and_failures(client, admin):
    ok = client.post("/api/admin/login", data={"username": "ADMIN", "password": ADMIN_PASSWORD})
    assert ok.status_code == 200 and ok.json()["token_type"] == "bearer"
    me = client.get("/api/admin/me", headers={"Authorization": f"Bearer {ok.json()['access_token']}"})
    assert me.json()["username"] == "admin"

    assert client.post("/api/admin/login", data={"username": "admin", "password": "wrong"}).status_code == 401
    assert client.post("/api/admin/login", data={"username": "ghost", "password": "x"}).status_code == 401


def test_admin_routes_require_valid_token(client, admin):
    assert client.get("/api/admin/reports").status_code == 401
    assert client.get("/api/admin/me", headers={"Authorization": "Bearer nonsense"}).status_code == 401
    assert client.post("/api/admin/reports/1/approve").status_code == 401


def test_login_lockout_after_repeated_failures(client, admin):
    for _ in range(5):
        client.post("/api/admin/login", data={"username": "admin", "password": "wrong"})
    r = client.post("/api/admin/login", data={"username": "admin", "password": ADMIN_PASSWORD})
    assert r.status_code == 429


# ---------- listing ----------
def test_list_filter_and_pagination(client, mailer, auth):
    make_found(client)
    make_lost_in_review(client, mailer)
    make_lost_unverified(client)

    pending = client.get("/api/admin/reports", params={"status": "PENDING_REVIEW"}, headers=auth).json()
    assert pending["total"] == 2
    only_found = client.get("/api/admin/reports", params={"type": "FOUND"}, headers=auth).json()
    assert only_found["total"] == 1
    paged = client.get("/api/admin/reports", params={"status": "PENDING_REVIEW", "page_size": 1},
                       headers=auth).json()
    assert len(paged["items"]) == 1 and paged["total"] == 2
    # admin view includes contact details
    assert paged["items"][0]["reporter_email"] == "manjeet@example.com"


# ---------- approve / reject / close ----------
def test_approve_found_creates_item_and_notifies(client, mailer, engine, auth):
    code = make_found(client)
    rid = report_id(client, auth, code)
    r = client.post(f"/api/admin/reports/{rid}/approve", json={"storage_location": "Security office"},
                    headers=auth)
    assert r.status_code == 200 and r.json()["status"] == "APPROVED" and r.json()["item_id"]
    with Session(engine) as s:
        item = s.scalars(select(Item)).one()
        assert item.status == ItemStatus.IN_CUSTODY and item.storage_location == "Security office"
    assert "approved" in mailer.sent[-1][1]
    assert client.post(f"/api/admin/reports/{rid}/approve", headers=auth).status_code == 409


def test_approve_lost_has_no_item(client, mailer, auth):
    code = make_lost_in_review(client, mailer)
    r = client.post(f"/api/admin/reports/{report_id(client, auth, code)}/approve", headers=auth)
    assert r.status_code == 200 and r.json()["item_id"] is None


def test_cannot_approve_unverified_lost_report(client, auth):
    code = make_lost_unverified(client)
    r = client.post(f"/api/admin/reports/{report_id(client, auth, code)}/approve", headers=auth)
    assert r.status_code == 409


def test_reject_requires_reason_and_is_visible_publicly(client, mailer, auth):
    code = make_found(client)
    rid = report_id(client, auth, code)
    assert client.post(f"/api/admin/reports/{rid}/reject", json={"reason": "no"}, headers=auth).status_code == 422
    r = client.post(f"/api/admin/reports/{rid}/reject", json={"reason": "Duplicate of another report"},
                    headers=auth)
    assert r.status_code == 200 and r.json()["status"] == "REJECTED"
    track = client.get(f"/api/reports/track/{code}").json()
    assert track["status"] == "REJECTED" and track["rejection_reason"] == "Duplicate of another report"
    assert "rejected" in mailer.sent[-1][1]
    assert client.post(f"/api/admin/reports/{rid}/reject", json={"reason": "again again"},
                       headers=auth).status_code == 409


def test_close_lost_only(client, mailer, auth):
    lost = make_lost_in_review(client, mailer)
    lid = report_id(client, auth, lost)
    body = {"reason": "Owner found it"}
    assert client.post(f"/api/admin/reports/{lid}/close", json=body, headers=auth).status_code == 409  # not approved yet
    client.post(f"/api/admin/reports/{lid}/approve", headers=auth)
    assert client.post(f"/api/admin/reports/{lid}/close", json=body, headers=auth).json()["status"] == "CLOSED"

    found = make_found(client)
    fid = report_id(client, auth, found)
    client.post(f"/api/admin/reports/{fid}/approve", headers=auth)
    assert client.post(f"/api/admin/reports/{fid}/close", json=body, headers=auth).status_code == 409


# ---------- audit ----------
def test_audit_log_records_actions(client, auth):
    client.post("/api/admin/login", data={"username": "admin", "password": "wrong"})
    rid = report_id(client, auth, make_found(client))
    client.post(f"/api/admin/reports/{rid}/reject", json={"reason": "Not a valid report"}, headers=auth)

    logs = client.get("/api/admin/audit-logs", headers=auth).json()
    actions = [i["action"] for i in logs["items"]]
    assert {"ADMIN_CREATED", "LOGIN_SUCCESS", "LOGIN_FAILED", "REPORT_REJECTED"} <= set(actions)
    assert logs["items"][0]["id"] > logs["items"][-1]["id"]  # newest first
    only = client.get("/api/admin/audit-logs", params={"action": "REPORT_REJECTED"}, headers=auth).json()
    assert only["total"] == 1 and only["items"][0]["details"]["reason"] == "Not a valid report"
