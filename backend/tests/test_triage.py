import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

import app.triage as triage


def register(client, email="triage@example.test", name="Triage User"):
    response = client.post(
        "/register",
        json={
            "name": name,
            "email": email,
            "password": "StrongPass123!",
        },
    )
    assert response.status_code == 201
    return response.json()


def login(client, email="triage@example.test"):
    response = client.post(
        "/token",
        data={
            "username": email,
            "password": "StrongPass123!",
        },
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def auth_headers(client):
    register(client)
    return login(client)


@pytest.fixture()
def triage_log_path(tmp_path, monkeypatch):
    log_path = tmp_path / "logs" / "triage_metrics.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(triage, "LOG_PATH", log_path)
    return log_path


@pytest.fixture()
def triage_prompt(tmp_path, monkeypatch):
    prompt_path = tmp_path / "triage_prompt.txt"
    prompt_path.write_text("System prompt for triage", encoding="utf-8")
    monkeypatch.setattr(triage, "PROMPT_PATH", prompt_path)
    return prompt_path


def make_completion(content, prompt_tokens=11, completion_tokens=22, include_usage=True):
    usage = (
        SimpleNamespace(prompt_tokens=prompt_tokens, completion_tokens=completion_tokens)
        if include_usage
        else None
    )
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
        usage=usage,
    )


def make_fake_client(create_result=None, create_side_effect=None):
    fake_client = SimpleNamespace()
    fake_client.chat = SimpleNamespace()
    fake_client.chat.completions = SimpleNamespace()
    fake_client.chat.completions.create = AsyncMock(
        return_value=create_result,
        side_effect=create_side_effect,
    )
    fake_client.close = AsyncMock()
    return fake_client


def test_mask_pii_masks_email_and_phone():
    masked, changed = triage.mask_pii(
        "Contact me at jane.doe@example.com or +1 (555) 123-4567."
    )

    assert "[EMAIL REDACTED]" in masked
    assert "[PHONE REDACTED]" in masked
    assert "jane.doe@example.com" not in masked
    assert "555" not in masked
    assert changed is True


def test_mask_pii_returns_original_when_no_pii():
    masked, changed = triage.mask_pii("Printer is offline in room 204")

    assert masked == "Printer is offline in room 204"
    assert changed is False


def test_manual_response_defaults():
    result = triage.manual_response()

    assert result.category == "Other"
    assert result.priority == "Medium"
    assert result.manual_triage is True
    assert result.latency_ms == 0
    assert result.prompt_tokens == 0
    assert result.completion_tokens == 0
    assert result.model == triage.MODEL
    assert "review this ticket" in result.suggested_reply.lower()


def test_write_metrics_writes_jsonl_record(tmp_path, monkeypatch):
    log_path = tmp_path / "triage_metrics.jsonl"
    monkeypatch.setattr(triage, "LOG_PATH", log_path)

    triage.write_metrics(12.34, 10, 20, False, "Software", "High")

    lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    record = json.loads(lines[0])
    assert record["latency_ms"] == 12.34
    assert record["prompt_tokens"] == 10
    assert record["completion_tokens"] == 20
    assert record["total_tokens"] == 30
    assert record["manual_triage"] is False
    assert record["category"] == "Software"
    assert record["priority"] == "High"
    assert record["model"] == triage.MODEL
    assert "timestamp" in record


def test_write_metrics_handles_oserror(monkeypatch, tmp_path):
    # Point to a directory path so opening for append fails.
    monkeypatch.setattr(triage, "LOG_PATH", tmp_path)

    # Should not raise even when file cannot be written.
    triage.write_metrics(1.0, 0, 0, True, "Other", "Medium")


def test_triage_requires_authentication(client):
    response = client.post(
        "/ai/triage",
        json={"title": "VPN issue", "description": "Cannot connect to VPN"},
    )

    assert response.status_code == 401


def test_triage_returns_manual_when_api_key_missing(client, monkeypatch, triage_log_path):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    headers = auth_headers(client)

    response = client.post(
        "/ai/triage",
        json={"title": "Need help", "description": "My laptop is slow"},
        headers=headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["manual_triage"] is True
    assert data["category"] == "Other"
    assert data["priority"] == "Medium"
    assert data["prompt_tokens"] == 0
    assert data["completion_tokens"] == 0

    record = json.loads(triage_log_path.read_text(encoding="utf-8").strip())
    assert record["manual_triage"] is True
    assert record["category"] == "Other"


def test_triage_returns_manual_when_prompt_missing(client, monkeypatch, triage_log_path, tmp_path):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr(triage, "PROMPT_PATH", tmp_path / "does_not_exist.txt")
    headers = auth_headers(client)

    response = client.post(
        "/ai/triage",
        json={"title": "Need help", "description": "My laptop is slow"},
        headers=headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["manual_triage"] is True
    assert data["latency_ms"] == 0
    record = json.loads(triage_log_path.read_text(encoding="utf-8").strip())
    assert record["manual_triage"] is True


def test_triage_success_masks_pii_and_returns_ai_result(
    client, monkeypatch, triage_log_path, triage_prompt
):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    fake_client = make_fake_client(
        create_result=make_completion(
            json.dumps(
                {
                    "category": "Account Access",
                    "priority": "High",
                    "suggested_reply": "Please reset the account using the approved process.",
                }
            ),
            prompt_tokens=33,
            completion_tokens=44,
        )
    )
    monkeypatch.setattr(triage, "AsyncOpenAI", lambda **kwargs: fake_client)
    headers = auth_headers(client)

    response = client.post(
        "/ai/triage",
        json={
            "title": "Locked out jane@example.com",
            "description": "Call me at 555-123-4567 for access reset.",
        },
        headers=headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["manual_triage"] is False
    assert data["category"] == "Account Access"
    assert data["priority"] == "High"
    assert data["prompt_tokens"] == 33
    assert data["completion_tokens"] == 44
    assert data["pii_masked"] is True
    assert data["latency_ms"] >= 0

    # Verify the model was called with masked content.
    create_call = fake_client.chat.completions.create.await_args
    assert create_call.kwargs["model"] == triage.MODEL
    assert create_call.kwargs["response_format"] == {"type": "json_object"}
    messages = create_call.kwargs["messages"]
    assert messages[0] == {"role": "system", "content": "System prompt for triage"}
    assert "[EMAIL REDACTED]" in messages[1]["content"]
    assert "[PHONE REDACTED]" in messages[1]["content"]
    assert "jane@example.com" not in messages[1]["content"]
    assert "555-123-4567" not in messages[1]["content"]

    fake_client.close.assert_awaited_once()

    record = json.loads(triage_log_path.read_text(encoding="utf-8").strip())
    assert record["manual_triage"] is False
    assert record["category"] == "Account Access"
    assert record["priority"] == "High"
    assert record["prompt_tokens"] == 33
    assert record["completion_tokens"] == 44


def test_triage_success_with_no_usage_reports_zero_tokens(
    client, monkeypatch, triage_log_path, triage_prompt
):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    fake_client = make_fake_client(
        create_result=make_completion(
            json.dumps(
                {
                    "category": "Hardware",
                    "priority": "Low",
                    "suggested_reply": "Please check the printer power and cable.",
                }
            ),
            include_usage=False,
        )
    )
    monkeypatch.setattr(triage, "AsyncOpenAI", lambda **kwargs: fake_client)
    headers = auth_headers(client)

    response = client.post(
        "/ai/triage",
        json={"title": "Printer issue", "description": "The office printer is offline."},
        headers=headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["manual_triage"] is False
    assert data["prompt_tokens"] == 0
    assert data["completion_tokens"] == 0
    assert data["pii_masked"] is False


def test_triage_invalid_ai_json_falls_back_to_manual(
    client, monkeypatch, triage_log_path, triage_prompt
):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    fake_client = make_fake_client(create_result=make_completion("not-json"))
    monkeypatch.setattr(triage, "AsyncOpenAI", lambda **kwargs: fake_client)
    headers = auth_headers(client)

    response = client.post(
        "/ai/triage",
        json={"title": "VPN issue", "description": "Cannot connect to VPN."},
        headers=headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["manual_triage"] is True
    assert data["category"] == "Other"
    assert data["priority"] == "Medium"
    assert data["pii_masked"] is False
    assert data["latency_ms"] >= 0
    # Validation failure should not retry.
    assert fake_client.chat.completions.create.await_count == 1
    fake_client.close.assert_awaited_once()


def test_triage_empty_ai_content_falls_back_to_manual(
    client, monkeypatch, triage_log_path, triage_prompt
):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    fake_client = make_fake_client(create_result=make_completion(""))
    monkeypatch.setattr(triage, "AsyncOpenAI", lambda **kwargs: fake_client)
    headers = auth_headers(client)

    response = client.post(
        "/ai/triage",
        json={"title": "Email issue", "description": "Cannot send emails."},
        headers=headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["manual_triage"] is True
    assert fake_client.chat.completions.create.await_count == 1


def test_triage_invalid_schema_falls_back_to_manual(
    client, monkeypatch, triage_log_path, triage_prompt
):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    fake_client = make_fake_client(
        create_result=make_completion(
            json.dumps(
                {
                    "category": "NotARealCategory",
                    "priority": "High",
                    "suggested_reply": "ok",
                }
            )
        )
    )
    monkeypatch.setattr(triage, "AsyncOpenAI", lambda **kwargs: fake_client)
    headers = auth_headers(client)

    response = client.post(
        "/ai/triage",
        json={"title": "App issue", "description": "App crashes on launch."},
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["manual_triage"] is True
    assert fake_client.chat.completions.create.await_count == 1


def test_triage_retries_transient_error_then_succeeds(
    client, monkeypatch, triage_log_path, triage_prompt
):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    success = make_completion(
        json.dumps(
            {
                "category": "Network",
                "priority": "High",
                "suggested_reply": "Please check the VPN gateway status and retry.",
            }
        )
    )
    fake_client = make_fake_client(create_side_effect=[RuntimeError("temporary"), success])
    monkeypatch.setattr(triage, "AsyncOpenAI", lambda **kwargs: fake_client)

    sleep_calls = []

    async def fake_sleep(seconds):
        sleep_calls.append(seconds)

    monkeypatch.setattr(triage.asyncio, "sleep", fake_sleep)
    headers = auth_headers(client)

    response = client.post(
        "/ai/triage",
        json={"title": "VPN down", "description": "Cannot connect from office."},
        headers=headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["manual_triage"] is False
    assert data["category"] == "Network"
    assert data["priority"] == "High"
    assert fake_client.chat.completions.create.await_count == 2
    assert sleep_calls == [0.5]
    fake_client.close.assert_awaited_once()


def test_triage_retries_then_falls_back_to_manual(
    client, monkeypatch, triage_log_path, triage_prompt
):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    fake_client = make_fake_client(
        create_side_effect=[RuntimeError("temporary"), RuntimeError("still failing")]
    )
    monkeypatch.setattr(triage, "AsyncOpenAI", lambda **kwargs: fake_client)

    async def fake_sleep(_seconds):
        return None

    monkeypatch.setattr(triage.asyncio, "sleep", fake_sleep)
    headers = auth_headers(client)

    response = client.post(
        "/ai/triage",
        json={"title": "VPN down", "description": "Cannot connect from office."},
        headers=headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["manual_triage"] is True
    assert data["category"] == "Other"
    assert data["priority"] == "Medium"
    assert data["pii_masked"] is False
    assert data["latency_ms"] >= 0
    assert fake_client.chat.completions.create.await_count == 2
    fake_client.close.assert_awaited_once()

    record = json.loads(triage_log_path.read_text(encoding="utf-8").strip())
    assert record["manual_triage"] is True
