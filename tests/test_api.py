from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from inbox_triage.api import app, get_triager
from inbox_triage.triage import TriageResult, Triager, train_category_fallback


@pytest.fixture
def client():
    fake = Mock(return_value=TriageResult("billing", "urgent", ["money"], "urgent", 2, True))
    app.dependency_overrides[get_triager] = lambda: fake
    yield TestClient(app), fake
    app.dependency_overrides.clear()


def test_triage_returns_result(client):
    c, fake = client
    r = c.post("/triage", json={"text": "  I was charged twice  "})
    assert r.status_code == 200
    assert r.json()["urgency"] == "urgent" and r.json()["rule_reasons"] == ["money"]
    fake.assert_called_once_with("I was charged twice")  # whitespace stripped


@pytest.mark.parametrize("text", ["", "   ", "x" * 5001])
def test_rejects_empty_or_huge_email(client, text):
    assert client[0].post("/triage", json={"text": text}).status_code == 422


def test_health_and_page(client):
    c, _ = client
    assert c.get("/health").json() == {"status": "ok"}
    assert "inbox-triage" in c.get("/").text


def test_fallback_model_trains_on_labels():
    # No LLM at all: the real fallback model still gives a valid category.
    result = Triager(None, train_category_fallback())("I want my money back for the broken lamp")
    assert result.category in {"order", "delivery", "billing", "refund", "account", "contact", "feedback"}
