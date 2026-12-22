from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
client.__enter__()  # runs the startup event (creates tables, seeds policies)


def submit(text, policy="MS-1001", amount=15000, name="r.txt", date="2026-12-01"):
    return client.post("/claims", data={"patient_name": "Ravi Kumar", "policy_number": policy,
                                        "hospital": "Apollo", "treatment_date": date, "claim_amount": amount},
                       files={"report": (name, text.encode(), "text/plain")})


def test_health_and_ready():
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/ready").status_code == 200


def test_approved_claim():
    r = submit("Patient admitted with dengue fever. Blood test done.")
    assert r.status_code == 201 and r.json()["status"] == "APPROVED"


def test_unknown_policy_rejected():
    assert submit("fever", policy="MS-9999").json()["status"] == "REJECTED"


def test_lapsed_policy_rejected():
    assert submit("fracture x-ray", policy="MS-1003").json()["engine"] == "policy-check"


def test_high_value_goes_to_manual_review():
    r = submit("Appendicitis surgery done.", policy="MS-1004", amount=250000)
    assert r.json()["status"] == "MANUAL_REVIEW" and "high_value" in r.json()["flags"]


def test_duplicate_report_flagged():
    submit("Typhoid fever treated, unique text 123")
    r = submit("Typhoid fever treated, unique text 123")
    assert "duplicate_report" in r.json()["flags"]


def test_bad_file_type():
    assert submit("fever", name="report.exe").status_code == 415


def test_future_date_refused():
    assert submit("fever", date="2099-01-01").status_code == 422


def test_reviewer_desk_flow():
    cid = submit("General wellness consultation, unique 456").json()["id"]
    assert client.post(f"/claims/{cid}/decision", json={"decision": "APPROVED"}).status_code == 401
    r = client.post(f"/claims/{cid}/decision", json={"decision": "APPROVED", "note": "checked bills"},
                    headers={"X-Reviewer-Key": "test-key"})
    assert r.status_code == 200 and r.json()["status"] == "APPROVED"


def test_metrics_exposed():
    body = client.get("/metrics").text
    assert "medishield_claims_total" in body and "medishield_manual_review_queue" in body
