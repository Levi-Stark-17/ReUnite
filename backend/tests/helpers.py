FORM = {
    "item_name": "Black leather wallet", "description": "Has a metro card inside",
    "category_id": "4", "color": "Black", "brand": "Wildcraft", "location": "Central Library",
    "event_date": "2026-10-20", "reporter_name": "Manjeet", "reporter_email": "manjeet@example.com",
    "reporter_phone": "9876543210",
}


def make_found(client, **over) -> str:
    r = client.post("/api/reports/found", data={**FORM, **over})
    assert r.status_code == 201
    return r.json()["tracking_code"]


def make_lost_unverified(client, **over) -> str:
    r = client.post("/api/reports/lost", data={**FORM, **over})
    assert r.status_code == 201
    return r.json()["tracking_code"]


def make_lost_in_review(client, mailer, **over) -> str:
    code = make_lost_unverified(client, **over)
    r = client.post(f"/api/reports/lost/{code}/otp/verify", json={"code": mailer.last_code()})
    assert r.status_code == 200
    return code


def report_id(client, auth, tracking_code: str) -> int:
    r = client.get("/api/admin/reports", params={"q": tracking_code}, headers=auth)
    return r.json()["items"][0]["id"]


PROOF = "Wallet has a photo of my sister and a metro card ending 4821 inside"


def approve(client, auth, code) -> int:
    rid = report_id(client, auth, code)
    assert client.post(f"/api/admin/reports/{rid}/approve", headers=auth).status_code == 200
    return rid


def matched_pair(client, mailer, auth, owner_email="owner@example.com"):
    """Lost + found reports, both approved, match confirmed. Returns (lost_code, found_code)."""
    lost = make_lost_in_review(client, mailer, reporter_email=owner_email)
    found = make_found(client)
    approve(client, auth, lost)
    approve(client, auth, found)
    mid = client.get("/api/admin/matches", headers=auth).json()["items"][0]["id"]
    assert client.post(f"/api/admin/matches/{mid}/confirm", headers=auth).status_code == 200
    return lost, found


def start_claim(client, lost, **over):
    return client.post("/api/claims", json={"tracking_code": lost, "claimant_name": "Manjeet",
                                            "proof_description": PROOF, **over})


def verified_claim(client, mailer, lost) -> None:
    assert start_claim(client, lost).status_code == 201
    r = client.post(f"/api/claims/{lost}/otp/verify", json={"code": mailer.last_code()})
    assert r.status_code == 200 and r.json()["status"] == "PENDING"


def admin_claim_id(client, auth, status=None) -> int:
    params = {"status": status} if status else {}
    return client.get("/api/admin/claims", params=params, headers=auth).json()["items"][0]["id"]
