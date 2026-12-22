from unittest import mock

import httpx

from app import reviewer
from app.config import settings


def test_rules_approves_covered_treatment():
    r = reviewer.rules_review("High fever and infection, blood test done.")
    assert r.verdict == "APPROVED" and "fever" in r.treatments


def test_rules_rejects_excluded_treatment():
    assert reviewer.rules_review("Cosmetic teeth whitening").verdict == "REJECTED"


def test_rules_unknown_goes_to_manual_review():
    assert reviewer.rules_review("General wellness chat").verdict == "MANUAL_REVIEW"


def test_gemini_failure_falls_back_to_rules():
    with mock.patch.object(type(settings), "ai_engine", new_callable=mock.PropertyMock, return_value="gemini"), \
         mock.patch("app.reviewer.httpx.post", side_effect=httpx.ConnectError("no network")):
        r = reviewer.review_report("Fracture, x-ray taken")
    assert r.engine == "rules-fallback" and r.verdict == "APPROVED"


def test_gemini_json_is_parsed():
    fake = mock.Mock()
    fake.raise_for_status.return_value = None
    fake.json.return_value = {"candidates": [{"content": {"parts": [{"text":
        '{"verdict": "approved", "reason": "Dengue treatment is covered.", "confidence": 0.92, "treatments": ["dengue"]}'}]}}]}
    with mock.patch("app.reviewer.httpx.post", return_value=fake):
        r = reviewer.gemini_review("Dengue fever, platelets low")
    assert r.verdict == "APPROVED" and r.engine == "gemini" and r.confidence == 0.92
