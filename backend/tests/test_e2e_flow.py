"""Whole-system tests: every workflow from first report to closed case, plus a route-wide security sweep."""
from fastapi.routing import APIRoute

from app.main import app
from tests.helpers import admin_claim_id, approve, matched_pair, report_id, verified_claim
from tests.test_collection_api import (HANDOVER as COLLECT_HANDOVER, admin_request_id, open_item,
                                       verified_request)

CLAIM_HANDOVER = {"received_by_name": "Manjeet", "id_proof_type": "COLLEGE_ID", "id_proof_last4": "4821"}


def audit_actions_oldest_first(client, auth):
    items = client.get("/api/admin/audit-logs", params={"page_size": 100}, headers=auth).json()["items"]
    return [i["action"] for i in reversed(items)]


def assert_in_order(actions, expected):
    pos = -1
    for name in expected:
        assert name in actions[pos + 1:], f"{name} missing or out of order in {actions}"
        pos = actions.index(name, pos + 1)


def test_owner_gets_item_back_lost_report_to_handover(client, mailer, auth):
    lost, found = matched_pair(client, mailer, auth, owner_email="owner@example.com")
    assert client.get(f"/api/reports/track/{lost}").json()["status"] == "MATCHED"

    verified_claim(client, mailer, lost)
    cid = admin_claim_id(client, auth, "PENDING")
    assert client.post(f"/api/admin/claims/{cid}/approve", headers=auth).status_code == 200
    assert client.post(f"/api/admin/claims/{cid}/handover", json=CLAIM_HANDOVER, headers=auth).status_code == 200

    for code in (lost, found):
        assert client.get(f"/api/reports/track/{code}").json()["status"] == "CLOSED"
    pending = client.get("/api/admin/dashboard", headers=auth).json()["pending"]
    assert all(v == 0 for v in pending.values()), pending

    assert_in_order(audit_actions_oldest_first(client, auth), [
        "ADMIN_CREATED", "LOGIN_SUCCESS", "REPORT_APPROVED", "MATCHES_SUGGESTED",
        "MATCH_CONFIRMED", "CLAIM_APPROVED", "HANDOVER_RECORDED"])
    # the owner was told about the match, the OTP, the approval and the handover
    subjects = [m[1].lower() for m in mailer.sent if m[0] == "owner@example.com"]
    assert any("match" in s for s in subjects) and any("handed over" in s for s in subjects)


def test_unclaimed_item_goes_to_any_user_via_collection(client, mailer, engine, auth):
    code, _ = open_item(client, engine, auth)           # approved -> aged 31 days -> swept -> opened
    assert client.get("/api/collection/items").json()["total"] == 1

    ref = verified_request(client, mailer, code, email="stranger@example.com")
    rid = admin_request_id(client, auth, "PENDING")
    assert client.post(f"/api/admin/collection-requests/{rid}/approve", headers=auth).status_code == 200
    done = client.post(f"/api/admin/collection-requests/{rid}/handover", json=COLLECT_HANDOVER, headers=auth)
    assert done.status_code == 200

    assert client.get(f"/api/collection/requests/{ref}").json()["status"] == "COLLECTED"
    assert client.get(f"/api/reports/track/{code}").json()["status"] == "CLOSED"
    assert client.get("/api/collection/items").json()["total"] == 0
    assert_in_order(audit_actions_oldest_first(client, auth), [
        "REPORT_APPROVED", "ITEM_FLAGGED_UNCLAIMED", "ITEM_OPENED_FOR_COLLECTION",
        "COLLECTION_APPROVED", "COLLECTION_HANDOVER_RECORDED"])


def test_every_admin_route_requires_a_token(client, admin):
    """Walks the real route table, so a future endpoint cannot be added without authentication."""
    checked = 0
    for route in app.routes:
        if not isinstance(route, APIRoute) or not route.path.startswith("/api/admin"):
            continue
        if route.path == "/api/admin/login":
            continue
        url = route.path.replace("{report_id}", "1").replace("{match_id}", "1") \
            .replace("{claim_id}", "1").replace("{item_id}", "1").replace("{request_id}", "1")
        assert "{" not in url, f"unhandled path parameter in {route.path}"
        for method in route.methods - {"HEAD", "OPTIONS"}:
            r = client.request(method, url)
            assert r.status_code == 401, f"{method} {route.path} answered {r.status_code} without a token"
            checked += 1
    assert checked >= 25


def test_public_responses_never_leak_contact_details(client, mailer, auth):
    lost, found = matched_pair(client, mailer, auth, owner_email="owner@example.com")
    for code in (lost, found):
        body = client.get(f"/api/reports/track/{code}").text
        assert "owner@example.com" not in body and "manjeet@example.com" not in body
        assert "9876543210" not in body
