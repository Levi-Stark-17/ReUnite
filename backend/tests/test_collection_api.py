from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.enums import ItemStatus
from app.models import HandoverRecord, Item, utcnow
from tests.helpers import PROOF, approve, make_found, make_lost_in_review, report_id

HANDOVER = {"received_by_name": "Riya Sharma", "id_proof_type": "AADHAAR", "id_proof_last4": "9012"}


def age_item(engine, item_id, days=31):
    with Session(engine) as s:
        s.get(Item, item_id).created_at = utcnow() - timedelta(days=days)
        s.commit()


def approved_found(client, auth, **over):
    code = make_found(client, **over)
    rid = approve(client, auth, code)
    item_id = client.get(f"/api/admin/reports/{rid}", headers=auth).json()["item_id"]
    return code, item_id


def open_item(client, engine, auth, **over):
    """Found report -> approved -> aged -> swept -> opened for collection. Returns (code, item_id)."""
    code, item_id = approved_found(client, auth, **over)
    age_item(engine, item_id)
    assert client.post("/api/admin/items/sweep-unclaimed", headers=auth).status_code == 200
    r = client.post(f"/api/admin/items/{item_id}/open-for-collection", json={"reason": "Unclaimed 30+ days"},
                    headers=auth)
    assert r.status_code == 200
    return code, item_id


def request(client, code, email="riya@example.com", **over):
    return client.post("/api/collection/requests", json={
        "tracking_code": code, "requester_name": "Riya Sharma", "requester_email": email,
        "reason": PROOF, **over})


def verified_request(client, mailer, code, email="riya@example.com") -> str:
    r = request(client, code, email)
    assert r.status_code == 201
    ref = r.json()["reference"]
    v = client.post(f"/api/collection/requests/{ref}/otp/verify", json={"code": mailer.last_code()})
    assert v.status_code == 200 and v.json()["status"] == "PENDING"
    return ref


def admin_request_id(client, auth, status=None):
    params = {"status": status} if status else {}
    return client.get("/api/admin/collection-requests", params=params, headers=auth).json()["items"][0]["id"]


# ---------------- unclaimed sweep ----------------
def test_sweep_flags_only_old_in_custody_items(client, engine, auth):
    _, old_id = approved_found(client, auth)
    _, fresh_id = approved_found(client, auth, item_name="Blue umbrella")
    age_item(engine, old_id, 31)
    age_item(engine, fresh_id, 5)
    r = client.post("/api/admin/items/sweep-unclaimed", headers=auth).json()
    assert r == {"flagged": 1, "item_ids": [old_id]}
    unclaimed = client.get("/api/admin/items", params={"status": "UNCLAIMED"}, headers=auth).json()
    assert unclaimed["total"] == 1 and unclaimed["items"][0]["age_days"] >= 31
    assert client.post("/api/admin/items/sweep-unclaimed", headers=auth).json()["flagged"] == 0
    actions = [i["action"] for i in client.get("/api/admin/audit-logs", headers=auth).json()["items"]]
    assert "ITEM_FLAGGED_UNCLAIMED" in actions


def test_open_for_collection_requires_unclaimed_and_reason(client, engine, auth):
    _, item_id = approved_found(client, auth)
    url = f"/api/admin/items/{item_id}/open-for-collection"
    assert client.post(url, json={"reason": "Unclaimed 30+ days"}, headers=auth).status_code == 409  # still in custody
    age_item(engine, item_id)
    client.post("/api/admin/items/sweep-unclaimed", headers=auth)
    assert client.post(url, json={"reason": "no"}, headers=auth).status_code == 422
    ok = client.post(url, json={"reason": "Unclaimed 30+ days"}, headers=auth)
    assert ok.status_code == 200 and ok.json()["status"] == "OPEN_FOR_COLLECTION"
    assert ok.json()["opened_for_collection_at"] is not None
    assert client.post(url, json={"reason": "Unclaimed 30+ days"}, headers=auth).status_code == 409


def test_unclaimed_item_can_still_be_matched_with_a_late_lost_report(client, mailer, engine, auth):
    _, item_id = approved_found(client, auth)
    age_item(engine, item_id)
    client.post("/api/admin/items/sweep-unclaimed", headers=auth)
    lost = make_lost_in_review(client, mailer, reporter_email="owner@example.com")
    approve(client, auth, lost)
    page = client.get("/api/admin/matches", headers=auth).json()
    assert page["total"] == 1
    assert client.post(f"/api/admin/matches/{page['items'][0]['id']}/confirm", headers=auth).status_code == 200
    with Session(engine) as s:
        assert s.get(Item, item_id).status == ItemStatus.MATCHED


def test_dashboard_counts(client, auth):
    code = make_found(client)
    d = client.get("/api/admin/dashboard", headers=auth).json()
    assert d["pending"]["reports_to_review"] == 1
    rid = report_id(client, auth, code)
    client.post(f"/api/admin/reports/{rid}/approve", headers=auth)
    d = client.get("/api/admin/dashboard", headers=auth).json()
    assert d["pending"]["reports_to_review"] == 0 and d["items"]["IN_CUSTODY"] == 1
    assert d["reports"]["APPROVED"] == 1


# ---------------- public listing ----------------
def test_public_listing_shows_only_open_items_and_hides_identifying_details(client, engine, auth):
    open_code, _ = open_item(client, engine, auth)
    approved_found(client, auth, item_name="Blue umbrella")  # approved, but not open
    page = client.get("/api/collection/items").json()
    assert page["total"] == 1
    item = page["items"][0]
    assert item["tracking_code"] == open_code
    for hidden in ("brand", "description", "image_url", "reporter_email", "reporter_phone", "reporter_name"):
        assert hidden not in item
    assert client.get(f"/api/collection/items/{open_code}").status_code == 200
    assert client.get("/api/collection/items", params={"q": "umbrella"}).json()["total"] == 0
    assert client.get("/api/collection/items", params={"category_id": 4}).json()["total"] == 1


def test_request_for_item_that_is_not_open_is_404(client, auth):
    code, _ = approved_found(client, auth)
    assert request(client, code).status_code == 404
    assert client.get(f"/api/collection/items/{code}").status_code == 404
    assert request(client, "LF-NOPE0000").status_code == 404


# ---------------- request flow ----------------
def test_full_collection_flow(client, mailer, engine, auth):
    code, item_id = open_item(client, engine, auth)
    r = request(client, code)
    assert r.status_code == 201 and r.json()["status"] == "PENDING_OTP"
    ref = r.json()["reference"]
    assert mailer.sent[-1][0] == "riya@example.com"
    otp = mailer.last_code()

    assert client.get("/api/admin/collection-requests", params={"status": "PENDING"},
                      headers=auth).json()["total"] == 0
    wrong = "000000" if otp != "000000" else "111111"
    bad = client.post(f"/api/collection/requests/{ref}/otp/verify", json={"code": wrong})
    assert bad.status_code == 400 and "4 attempt(s) left" in bad.json()["detail"]
    ok = client.post(f"/api/collection/requests/{ref}/otp/verify", json={"code": otp})
    assert ok.status_code == 200 and ok.json()["status"] == "PENDING"

    rid = admin_request_id(client, auth, "PENDING")
    detail = client.get(f"/api/admin/collection-requests/{rid}", headers=auth).json()
    assert detail["requester_email"] == "riya@example.com" and detail["found"]["brand"] == "Wildcraft"
    assert client.post(f"/api/admin/collection-requests/{rid}/handover", json=HANDOVER,
                       headers=auth).status_code == 409  # not approved yet
    assert client.post(f"/api/admin/collection-requests/{rid}/approve", json={"remarks": "Described contents"},
                       headers=auth).json()["status"] == "APPROVED"
    assert "approved" in mailer.sent[-1][1]

    done = client.post(f"/api/admin/collection-requests/{rid}/handover", json=HANDOVER, headers=auth)
    assert done.status_code == 200 and done.json()["status"] == "COLLECTED"
    assert done.json()["handover"]["kind"] == "COLLECTION" and done.json()["handover"]["id_proof_last4"] == "9012"
    assert client.get(f"/api/collection/requests/{ref}").json()["collected_at"] is not None
    assert client.get(f"/api/reports/track/{code}").json()["status"] == "CLOSED"
    with Session(engine) as s:
        assert s.get(Item, item_id).status == ItemStatus.HANDED_OVER
        rec = s.scalars(select(HandoverRecord)).one()
        assert rec.claim_id is None and rec.collection_request_id is not None
    assert client.get(f"/api/collection/items/{code}").status_code == 404  # no longer listed
    handovers = client.get("/api/admin/handovers", headers=auth).json()
    assert handovers["total"] == 1 and handovers["items"][0]["kind"] == "COLLECTION"
    assert client.post(f"/api/admin/collection-requests/{rid}/handover", json=HANDOVER,
                       headers=auth).status_code == 409


def test_request_validation_and_otp_not_stored_plain(client, mailer, engine, auth):
    code, _ = open_item(client, engine, auth)
    assert request(client, code, reason="too short").status_code == 422
    assert request(client, code, requester_email="not-an-email").status_code == 422
    assert request(client, code).status_code == 201
    otp = mailer.last_code()
    from app.models import Notification, OtpVerification
    with Session(engine) as s:
        row = s.scalars(select(OtpVerification).where(OtpVerification.purpose == "COLLECTION")).one()
        assert row.code_hash != otp and row.email == "riya@example.com"
        assert all(otp not in n.body for n in s.scalars(select(Notification)))


def test_resend_invalidates_previous_code(client, mailer, engine, auth):
    code, _ = open_item(client, engine, auth)
    ref = request(client, code).json()["reference"]
    old = mailer.last_code()
    assert client.post(f"/api/collection/requests/{ref}/otp/resend").status_code == 200
    new = mailer.last_code()
    if old != new:
        assert client.post(f"/api/collection/requests/{ref}/otp/verify", json={"code": old}).status_code == 400
    assert client.post(f"/api/collection/requests/{ref}/otp/verify", json={"code": new}).status_code == 200
    assert client.post(f"/api/collection/requests/{ref}/otp/resend").status_code == 409


def test_only_one_active_request_per_item(client, mailer, engine, auth):
    code, _ = open_item(client, engine, auth)
    # B starts first but does not verify yet
    b_ref = request(client, code, email="b@example.com").json()["reference"]
    b_otp = mailer.last_code()
    # A starts and verifies -> under review
    verified_request(client, mailer, code, email="a@example.com")
    assert request(client, code, email="c@example.com").status_code == 409
    # B's late verification is refused because A is already under review
    late = client.post(f"/api/collection/requests/{b_ref}/otp/verify", json={"code": b_otp})
    assert late.status_code == 409
    # after A is rejected, B may continue
    a_id = admin_request_id(client, auth, "PENDING")
    client.post(f"/api/admin/collection-requests/{a_id}/reject", json={"reason": "Could not describe contents"},
                headers=auth)
    again = client.post(f"/api/collection/requests/{b_ref}/otp/verify", json={"code": b_otp})
    assert again.status_code == 200 and again.json()["status"] == "PENDING"


def test_reject_notifies_and_per_email_limit(client, mailer, engine, auth):
    code, _ = open_item(client, engine, auth)
    for _ in range(3):
        ref = verified_request(client, mailer, code)
        rid = admin_request_id(client, auth, "PENDING")
        assert client.post(f"/api/admin/collection-requests/{rid}/reject", json={"reason": "no"},
                           headers=auth).status_code == 422
        r = client.post(f"/api/admin/collection-requests/{rid}/reject", json={"reason": "Details do not match"},
                        headers=auth)
        assert r.json()["status"] == "REJECTED"
        pub = client.get(f"/api/collection/requests/{ref}").json()
        assert pub["rejection_reason"] == "Details do not match"
        assert "not approved" in mailer.sent[-1][1]
    assert request(client, code).status_code == 409                              # same email: limit reached
    assert request(client, code, email="other@example.com").status_code == 201   # someone else may try


def test_new_attempt_supersedes_own_unverified_request(client, engine, auth):
    code, _ = open_item(client, engine, auth)
    request(client, code)
    request(client, code)
    assert client.get("/api/admin/collection-requests", params={"status": "CANCELLED"},
                      headers=auth).json()["total"] == 1


def test_phase6_admin_endpoints_require_auth(client, admin):
    for method, url in [("get", "/api/admin/dashboard"), ("get", "/api/admin/items"),
                        ("post", "/api/admin/items/sweep-unclaimed"),
                        ("post", "/api/admin/items/1/open-for-collection"),
                        ("get", "/api/admin/collection-requests"),
                        ("post", "/api/admin/collection-requests/1/approve")]:
        assert getattr(client, method)(url).status_code == 401, url
