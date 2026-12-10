from sqlalchemy import select
from sqlalchemy.orm import Session

from app.enums import ItemStatus
from app.models import HandoverRecord, Item
from tests.helpers import (admin_claim_id, approve, make_lost_in_review, matched_pair, start_claim,
                           verified_claim)

HANDOVER = {"received_by_name": "Manjeet", "id_proof_type": "COLLEGE_ID", "id_proof_last4": "4821"}


def test_claim_needs_confirmed_match(client, mailer, auth):
    assert start_claim(client, "LF-NOPE0000").status_code == 404
    lost = make_lost_in_review(client, mailer)
    approve(client, auth, lost)  # approved but not matched
    assert start_claim(client, lost).status_code == 409


def test_claim_validation(client, mailer, auth):
    lost, _ = matched_pair(client, mailer, auth)
    assert start_claim(client, lost, proof_description="too short").status_code == 422


def test_otp_goes_to_registered_owner_email_and_is_not_stored_plain(client, mailer, engine, auth):
    lost, _ = matched_pair(client, mailer, auth, owner_email="owner@example.com")
    r = start_claim(client, lost)
    assert r.status_code == 201 and r.json()["status"] == "PENDING_OTP"
    assert mailer.sent[-1][0] == "owner@example.com"
    code = mailer.last_code()
    from app.models import Notification, OtpVerification
    with Session(engine) as s:
        otp = s.scalars(select(OtpVerification).where(OtpVerification.purpose == "CLAIM")).one()
        assert otp.code_hash != code and otp.claim_id is not None
        assert all(code not in n.body for n in s.scalars(select(Notification)))


def test_unverified_claim_is_not_reviewable(client, mailer, auth):
    lost, _ = matched_pair(client, mailer, auth)
    start_claim(client, lost)
    assert client.get("/api/admin/claims", params={"status": "PENDING"}, headers=auth).json()["total"] == 0
    cid = admin_claim_id(client, auth, "PENDING_OTP")
    assert client.post(f"/api/admin/claims/{cid}/approve", headers=auth).status_code == 409


def test_wrong_otp_then_resend_invalidates_old(client, mailer, auth):
    lost, _ = matched_pair(client, mailer, auth)
    start_claim(client, lost)
    old = mailer.last_code()
    bad = client.post(f"/api/claims/{lost}/otp/verify", json={"code": "000000" if old != "000000" else "111111"})
    assert bad.status_code == 400 and "4 attempt(s) left" in bad.json()["detail"]
    assert client.post(f"/api/claims/{lost}/otp/resend").status_code == 200
    new = mailer.last_code()
    if old != new:
        assert client.post(f"/api/claims/{lost}/otp/verify", json={"code": old}).status_code == 400
    assert client.post(f"/api/claims/{lost}/otp/verify", json={"code": new}).status_code == 200
    assert client.post(f"/api/claims/{lost}/otp/resend").status_code == 409  # already verified


def test_full_flow_claim_approve_handover(client, mailer, engine, auth):
    lost, found = matched_pair(client, mailer, auth)
    verified_claim(client, mailer, lost)
    cid = admin_claim_id(client, auth, "PENDING")

    detail = client.get(f"/api/admin/claims/{cid}", headers=auth).json()
    assert detail["proof_description"] and detail["lost"]["tracking_code"] == lost
    assert detail["found"]["tracking_code"] == found and detail["match_score"] >= 50

    # cannot hand over before approval
    assert client.post(f"/api/admin/claims/{cid}/handover", json=HANDOVER, headers=auth).status_code == 409
    ok = client.post(f"/api/admin/claims/{cid}/approve", json={"remarks": "Proof matches"}, headers=auth)
    assert ok.status_code == 200 and ok.json()["status"] == "APPROVED"
    assert "approved" in mailer.sent[-1][1]
    assert client.get(f"/api/claims/{lost}").json()["status"] == "APPROVED"

    done = client.post(f"/api/admin/claims/{cid}/handover", json=HANDOVER, headers=auth)
    assert done.status_code == 200 and done.json()["handover"]["id_proof_last4"] == "4821"
    assert client.get(f"/api/reports/track/{lost}").json()["status"] == "CLOSED"
    assert client.get(f"/api/reports/track/{found}").json()["status"] == "CLOSED"
    assert client.get(f"/api/claims/{lost}").json()["handed_over_at"] is not None
    with Session(engine) as s:
        assert s.scalars(select(Item)).one().status == ItemStatus.HANDED_OVER
        assert s.scalars(select(HandoverRecord)).one().received_by_name == "Manjeet"

    assert client.post(f"/api/admin/claims/{cid}/handover", json=HANDOVER, headers=auth).status_code == 409
    assert client.get("/api/admin/handovers", headers=auth).json()["total"] == 1
    actions = [i["action"] for i in client.get("/api/admin/audit-logs", headers=auth).json()["items"]]
    assert {"CLAIM_APPROVED", "HANDOVER_RECORDED"} <= set(actions)


def test_handover_validation_stores_only_last4(client, mailer, auth):
    lost, _ = matched_pair(client, mailer, auth)
    verified_claim(client, mailer, lost)
    cid = admin_claim_id(client, auth)
    client.post(f"/api/admin/claims/{cid}/approve", headers=auth)
    full_number = {**HANDOVER, "id_proof_last4": "123456789012"}
    assert client.post(f"/api/admin/claims/{cid}/handover", json=full_number, headers=auth).status_code == 422
    bad_type = {**HANDOVER, "id_proof_type": "LIBRARY_CARD"}
    assert client.post(f"/api/admin/claims/{cid}/handover", json=bad_type, headers=auth).status_code == 422


def test_reject_then_retry_until_limit(client, mailer, auth):
    lost, _ = matched_pair(client, mailer, auth)
    for attempt in range(3):
        verified_claim(client, mailer, lost)
        cid = admin_claim_id(client, auth, "PENDING")
        assert client.post(f"/api/admin/claims/{cid}/reject", json={"reason": "no"}, headers=auth).status_code == 422
        r = client.post(f"/api/admin/claims/{cid}/reject", json={"reason": "Proof is too vague"}, headers=auth)
        assert r.json()["status"] == "REJECTED"
        pub = client.get(f"/api/claims/{lost}").json()
        assert pub["status"] == "REJECTED" and pub["rejection_reason"] == "Proof is too vague"
        assert "not approved" in mailer.sent[-1][1]
    assert start_claim(client, lost).status_code == 409  # attempt limit reached


def test_duplicate_claims_blocked_and_unverified_superseded(client, mailer, auth):
    lost, _ = matched_pair(client, mailer, auth)
    assert start_claim(client, lost).status_code == 201
    assert start_claim(client, lost).status_code == 201  # replaces the unverified one
    assert client.get("/api/admin/claims", params={"status": "CANCELLED"}, headers=auth).json()["total"] == 1
    client.post(f"/api/claims/{lost}/otp/verify", json={"code": mailer.last_code()})
    assert start_claim(client, lost).status_code == 409  # one is now under review


def test_claim_endpoints_require_admin_auth(client, admin):
    assert client.get("/api/admin/claims").status_code == 401
    assert client.post("/api/admin/claims/1/approve").status_code == 401
    assert client.post("/api/admin/claims/1/handover", json=HANDOVER).status_code == 401
    assert client.get("/api/admin/handovers").status_code == 401


def test_handover_response_includes_record_immediately(client, mailer, auth):
    lost, _ = matched_pair(client, mailer, auth)
    verified_claim(client, mailer, lost)
    cid = admin_claim_id(client, auth)
    client.post(f"/api/admin/claims/{cid}/approve", headers=auth)
    done = client.post(f"/api/admin/claims/{cid}/handover", json=HANDOVER, headers=auth).json()
    assert done["handover"]["kind"] == "CLAIM" and done["handover"]["claim_id"] == cid
