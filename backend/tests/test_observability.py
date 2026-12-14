import json
import logging
import os
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import SpanKind, StatusCode

from app import triage
from app.observability import JsonFormatter, log_event


@pytest.fixture(scope="module")
def memory_exporter():
    exporter = InMemorySpanExporter()

    # conftest disables the SDK during application import so no OTLP exporter
    # is created. Temporarily enable it to build the in-memory test provider.
    previous = os.environ.get("OTEL_SDK_DISABLED")
    os.environ["OTEL_SDK_DISABLED"] = "false"
    try:
        provider = TracerProvider()
    finally:
        if previous is None:
            os.environ.pop("OTEL_SDK_DISABLED", None)
        else:
            os.environ["OTEL_SDK_DISABLED"] = previous

    provider.add_span_processor(SimpleSpanProcessor(exporter))
    trace.set_tracer_provider(provider)

    yield exporter

    provider.shutdown()


@pytest.fixture()
def exported_spans(memory_exporter):
    memory_exporter.clear()
    return memory_exporter


@pytest.fixture()
def triage_prompt(tmp_path, monkeypatch):
    prompt_path = tmp_path / "triage_prompt.txt"
    prompt_path.write_text("System prompt for triage", encoding="utf-8")
    monkeypatch.setattr(triage, "PROMPT_PATH", prompt_path)
    return prompt_path


@pytest.fixture()
def triage_log_path(tmp_path, monkeypatch):
    log_path = tmp_path / "logs" / "triage_metrics.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(triage, "LOG_PATH", log_path)
    return log_path


def auth_headers(client):
    register_response = client.post(
        "/register",
        json={
            "name": "Observability User",
            "email": "observability@example.test",
            "password": "StrongPass123!",
        },
    )
    assert register_response.status_code == 201

    login_response = client.post(
        "/token",
        data={
            "username": "observability@example.test",
            "password": "StrongPass123!",
        },
    )
    assert login_response.status_code == 200
    return {"Authorization": f"Bearer {login_response.json()['access_token']}"}


def make_completion(content, prompt_tokens=11, completion_tokens=22, include_usage=True):
    usage = (
        SimpleNamespace(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
        )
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


def valid_ai_content(category="Software", priority="High", reply=None):
    return json.dumps(
        {
            "category": category,
            "priority": priority,
            "suggested_reply": reply
            or "Restart the application and verify the configuration.",
        }
    )


def llm_spans(exporter):
    return [span for span in exporter.get_finished_spans() if span.name == "groq.llm.call"]


def test_structured_event_log_includes_trace_correlation(exported_spans, caplog):
    caplog.set_level(logging.INFO, logger="app.events")
    tracer = trace.get_tracer("observability-test")

    with tracer.start_as_current_span("test.span") as span:
        log_event(
            "llm.completed",
            model=triage.MODEL,
            latency_ms=12.5,
            prompt_tokens=3,
        )

    record = next(
        record for record in caplog.records if record.name == "app.events"
    )
    payload = json.loads(JsonFormatter().format(record))

    assert payload["severity"] == "INFO"
    assert payload["service"] == "ai-ticket-triage-api"
    assert payload["event"] == "llm.completed"
    assert payload["model"] == triage.MODEL
    assert payload["latency_ms"] == 12.5
    assert payload["trace_id"] == format(span.context.trace_id, "032x")
    assert payload["span_id"] == format(span.context.span_id, "016x")


def test_triage_creates_llm_child_span_with_attributes(
    client, exported_spans, triage_prompt, triage_log_path, monkeypatch
):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    fake_client = make_fake_client(
        create_result=make_completion(
            valid_ai_content(),
            prompt_tokens=33,
            completion_tokens=44,
        )
    )
    monkeypatch.setattr(triage, "AsyncOpenAI", lambda **kwargs: fake_client)

    response = client.post(
        "/ai/triage",
        json={
            "title": "Locked out jane@example.com",
            "description": "Call me at 555-123-4567 for access reset.",
        },
        headers=auth_headers(client),
    )

    assert response.status_code == 200
    assert response.json()["manual_triage"] is False

    spans = llm_spans(exported_spans)
    assert len(spans) == 1
    llm_span = spans[0]

    assert llm_span.attributes["gen_ai.system"] == "groq"
    assert llm_span.attributes["gen_ai.request.model"] == triage.MODEL
    assert llm_span.attributes["gen_ai.usage.input_tokens"] == 33
    assert llm_span.attributes["gen_ai.usage.output_tokens"] == 44
    assert llm_span.status.status_code == StatusCode.OK

    # The LLM span must be a child of the instrumented HTTP server span.
    assert llm_span.parent is not None
    server_spans = [
        span
        for span in exported_spans.get_finished_spans()
        if span.kind == SpanKind.SERVER
    ]
    assert any(
        span.context.span_id == llm_span.parent.span_id for span in server_spans
    )

    # Prompt and response contents must never be attached to the span.
    attribute_text = json.dumps(
        {key: str(value) for key, value in llm_span.attributes.items()}
    )
    assert "Locked out" not in attribute_text
    assert "jane@example.com" not in attribute_text
    assert "555-123-4567" not in attribute_text
    assert "Restart the application" not in attribute_text


def test_llm_span_records_measured_latency(
    client, exported_spans, triage_prompt, triage_log_path, monkeypatch
):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    fake_client = make_fake_client(
        create_result=make_completion(valid_ai_content(), include_usage=False)
    )
    monkeypatch.setattr(triage, "AsyncOpenAI", lambda **kwargs: fake_client)

    clock_values = iter([1.0, 2.0, 2.125, 2.5])
    monkeypatch.setattr(
        triage,
        "time",
        SimpleNamespace(perf_counter=lambda: next(clock_values)),
    )

    response = client.post(
        "/ai/triage",
        json={"title": "VPN issue", "description": "Cannot connect to VPN."},
        headers=auth_headers(client),
    )

    assert response.status_code == 200
    spans = llm_spans(exported_spans)
    assert len(spans) == 1
    assert spans[0].attributes["llm.latency_ms"] == 125.0


def test_llm_span_omits_token_attributes_when_usage_unavailable(
    client, exported_spans, triage_prompt, triage_log_path, monkeypatch
):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    fake_client = make_fake_client(
        create_result=make_completion(valid_ai_content(), include_usage=False)
    )
    monkeypatch.setattr(triage, "AsyncOpenAI", lambda **kwargs: fake_client)

    response = client.post(
        "/ai/triage",
        json={"title": "Printer issue", "description": "The printer is offline."},
        headers=auth_headers(client),
    )

    assert response.status_code == 200
    spans = llm_spans(exported_spans)
    assert len(spans) == 1
    assert "gen_ai.usage.input_tokens" not in spans[0].attributes
    assert "gen_ai.usage.output_tokens" not in spans[0].attributes


def test_llm_span_records_error_for_provider_failure(
    client, exported_spans, triage_prompt, triage_log_path, monkeypatch
):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    fake_client = make_fake_client(
        create_side_effect=[RuntimeError("temporary"), RuntimeError("still failing")]
    )
    monkeypatch.setattr(triage, "AsyncOpenAI", lambda **kwargs: fake_client)

    async def fake_sleep(_seconds):
        return None

    monkeypatch.setattr(triage.asyncio, "sleep", fake_sleep)

    response = client.post(
        "/ai/triage",
        json={"title": "VPN down", "description": "Cannot connect from office."},
        headers=auth_headers(client),
    )

    assert response.status_code == 200
    data = response.json()
    assert data["manual_triage"] is True
    assert data["category"] == "Other"
    assert fake_client.chat.completions.create.await_count == 2

    spans = llm_spans(exported_spans)
    assert len(spans) == 2
    for span in spans:
        assert span.status.status_code == StatusCode.ERROR
        assert span.attributes["error.type"] == "RuntimeError"
        assert span.attributes["llm.latency_ms"] >= 0
        assert "gen_ai.usage.input_tokens" not in span.attributes
        assert "gen_ai.usage.output_tokens" not in span.attributes
        assert "temporary" not in json.dumps(
            {key: str(value) for key, value in span.attributes.items()}
        )


def test_llm_span_marks_failed_attempt_then_successful_retry(
    client, exported_spans, triage_prompt, triage_log_path, monkeypatch
):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    success = make_completion(
        valid_ai_content(category="Network", priority="High"),
        prompt_tokens=7,
        completion_tokens=9,
    )
    fake_client = make_fake_client(
        create_side_effect=[RuntimeError("temporary"), success]
    )
    monkeypatch.setattr(triage, "AsyncOpenAI", lambda **kwargs: fake_client)

    async def fake_sleep(_seconds):
        return None

    monkeypatch.setattr(triage.asyncio, "sleep", fake_sleep)

    response = client.post(
        "/ai/triage",
        json={"title": "VPN down", "description": "Cannot connect from office."},
        headers=auth_headers(client),
    )

    assert response.status_code == 200
    data = response.json()
    assert data["manual_triage"] is False
    assert data["category"] == "Network"
    assert fake_client.chat.completions.create.await_count == 2

    spans = llm_spans(exported_spans)
    assert len(spans) == 2
    assert spans[0].status.status_code == StatusCode.ERROR
    assert spans[1].status.status_code == StatusCode.OK
    assert "gen_ai.usage.input_tokens" not in spans[0].attributes
    assert spans[1].attributes["gen_ai.usage.input_tokens"] == 7
    assert spans[1].attributes["gen_ai.usage.output_tokens"] == 9
