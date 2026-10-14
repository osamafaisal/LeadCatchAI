import httpx
import anthropic
import pytest
from fastapi.testclient import TestClient

from call_agent import api
from call_agent.extractor import ExtractionError
from call_agent.models import Lead

KEY = "test-key"
HEADERS = {"X-API-Key": KEY}


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("APP_API_KEY", KEY)
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(
        api, "extract_lead",
        lambda text: Lead(prospect_name="Dana Whitfield", urgency="high"),
    )
    return TestClient(api.app)


def post_call(client, transcript="AI: hi\nCaller: hello", headers=HEADERS):
    return client.post("/calls", json={"transcript": transcript}, headers=headers)


def test_health_needs_no_key(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_missing_key_is_rejected(client):
    assert post_call(client, headers={}).status_code == 401
    assert client.get("/leads").status_code == 401


def test_wrong_key_is_rejected(client):
    response = post_call(client, headers={"X-API-Key": "wrong"})
    assert response.status_code == 401


def test_unconfigured_server_refuses_everything(client, monkeypatch):
    monkeypatch.delenv("APP_API_KEY", raising=False)
    assert post_call(client).status_code == 503
    assert client.get("/leads", headers=HEADERS).status_code == 503


def test_create_call_returns_saved_lead_and_summary(client):
    response = post_call(client)
    assert response.status_code == 201
    body = response.json()
    assert body["id"] == 1
    assert body["lead"]["prospect_name"] == "Dana Whitfield"
    assert body["lead"]["urgency"] == "high"
    assert "CALL SUMMARY" in body["summary"]


def test_saved_lead_can_be_fetched(client):
    lead_id = post_call(client).json()["id"]
    response = client.get(f"/leads/{lead_id}", headers=HEADERS)
    assert response.status_code == 200
    assert response.json()["lead"]["prospect_name"] == "Dana Whitfield"


def test_unknown_lead_returns_404(client):
    assert client.get("/leads/999", headers=HEADERS).status_code == 404


def test_list_is_newest_first(client):
    post_call(client)
    post_call(client)
    ids = [item["id"] for item in client.get("/leads", headers=HEADERS).json()]
    assert ids == [2, 1]


def test_paging_limits_are_enforced(client):
    post_call(client)
    post_call(client)
    ok = client.get("/leads?limit=1", headers=HEADERS)
    assert ok.status_code == 200 and len(ok.json()) == 1
    assert client.get("/leads?limit=0", headers=HEADERS).status_code == 422
    assert client.get("/leads?limit=201", headers=HEADERS).status_code == 422


@pytest.mark.parametrize("transcript", ["", "   "])
def test_empty_or_whitespace_transcript_is_rejected(client, transcript):
    assert post_call(client, transcript=transcript).status_code == 422


def test_oversized_transcript_is_rejected(client):
    too_big = "x" * (api.MAX_TRANSCRIPT_CHARS + 1)
    assert post_call(client, transcript=too_big).status_code == 422


def test_missing_transcript_field_is_rejected(client):
    response = client.post("/calls", json={}, headers=HEADERS)
    assert response.status_code == 422


def test_extraction_failure_returns_502_without_details(client, monkeypatch):
    def fail(text):
        raise ExtractionError("secret internal details")

    monkeypatch.setattr(api, "extract_lead", fail)
    response = post_call(client)
    assert response.status_code == 502
    assert "secret internal details" not in response.text


def test_ai_service_failure_returns_502(client, monkeypatch):
    def fail(text):
        raise anthropic.APIConnectionError(
            request=httpx.Request("POST", "https://example.com")
        )

    monkeypatch.setattr(api, "extract_lead", fail)
    assert post_call(client).status_code == 502


def test_failed_extraction_saves_nothing(client, monkeypatch):
    def fail(text):
        raise ExtractionError("boom")

    monkeypatch.setattr(api, "extract_lead", fail)
    post_call(client)
    assert client.get("/leads", headers=HEADERS).json() == []