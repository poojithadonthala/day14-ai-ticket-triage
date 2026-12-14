import asyncio
import json
import logging
import os
import re
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends
from openai import AsyncOpenAI
from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode
from pydantic import BaseModel, Field, ValidationError

from app.auth import get_current_user
from app.models import User
from app.observability import log_event

router = APIRouter(tags=["AI Triage"])

tracer = trace.get_tracer("ai-ticket-triage-api.triage")

PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "triage_prompt.txt"
LOG_PATH = Path(__file__).resolve().parent.parent / "logs" / "triage_metrics.jsonl"

MODEL = "openai/gpt-oss-120b"
BASE_URL = "https://api.groq.com/openai/v1"

EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_PATTERN = re.compile(r"(?<!\w)(?:\+?\d[\d\s().-]{7,}\d)(?!\w)")


class TriageRequest(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    description: str = Field(min_length=1, max_length=5000)


class TriageAIOutput(BaseModel):
    category: Literal[
        "Account Access", "Hardware", "Software",
        "Network", "Email", "Other"
    ]
    priority: Literal["Low", "Medium", "High"]
    suggested_reply: str = Field(min_length=5, max_length=2000)


class TriageResponse(TriageAIOutput):
    manual_triage: bool = False
    latency_ms: float = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    model: str = MODEL
    pii_masked: bool = True


def mask_pii(value: str) -> tuple[str, bool]:
    masked = EMAIL_PATTERN.sub("[EMAIL REDACTED]", value)
    masked = PHONE_PATTERN.sub("[PHONE REDACTED]", masked)
    return masked, masked != value


def manual_response(latency_ms: float = 0) -> TriageResponse:
    return TriageResponse(
        category="Other",
        priority="Medium",
        suggested_reply=(
            "Please review this ticket and assign the appropriate "
            "category and priority. Add a response after checking the details."
        ),
        manual_triage=True,
        latency_ms=round(latency_ms, 2),
        prompt_tokens=0,
        completion_tokens=0,
    )


def write_metrics(
    latency_ms: float,
    prompt_tokens: int,
    completion_tokens: int,
    manual_triage: bool,
    category: str,
    priority: str,
) -> None:
    record = {
        "timestamp": datetime.now(UTC).isoformat(),
        "latency_ms": round(latency_ms, 2),
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": prompt_tokens + completion_tokens,
        "manual_triage": manual_triage,
        "category": category,
        "priority": priority,
        "model": MODEL,
    }
    try:
        with LOG_PATH.open("a", encoding="utf-8") as file:
            file.write(json.dumps(record) + "\n")
    except OSError:
        # Metrics failure must not prevent ticket triage.
        pass


def _fallback_result(latency_ms: float = 0, *, pii_masked: bool = True) -> TriageResponse:
    """Build a manual-triage fallback response and record its metrics."""
    result = manual_response(latency_ms)
    result.pii_masked = pii_masked
    write_metrics(latency_ms, 0, 0, True, result.category, result.priority)
    return result


def _usage_counts(completion) -> tuple[int, int]:
    usage = completion.usage
    if not usage:
        return 0, 0
    return usage.prompt_tokens, usage.completion_tokens


@router.post("/ai/triage", response_model=TriageResponse)
async def create_ai_triage(
    ticket: TriageRequest,
    current_user: User = Depends(get_current_user),
):
    # Authentication is enforced by get_current_user.
    del current_user

    started = time.perf_counter()
    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        return _fallback_result()

    try:
        prompt = PROMPT_PATH.read_text(encoding="utf-8")
    except OSError:
        return _fallback_result()

    safe_title, title_masked = mask_pii(ticket.title)
    safe_description, description_masked = mask_pii(ticket.description)
    pii_was_masked = title_masked or description_masked

    client = AsyncOpenAI(
        api_key=api_key,
        base_url=BASE_URL,
        timeout=15.0,
        max_retries=0,
    )

    log_event("triage.started", model=MODEL)

    try:
        for attempt in range(2):
            llm_started = time.perf_counter()
            try:
                with tracer.start_as_current_span(
                    "groq.llm.call",
                    record_exception=False,
                    set_status_on_exception=False,
                ) as span:
                    span.set_attribute("gen_ai.system", "groq")
                    span.set_attribute("gen_ai.request.model", MODEL)

                    try:
                        completion = await client.chat.completions.create(
                            model=MODEL,
                            messages=[
                                {"role": "system", "content": prompt},
                                {
                                    "role": "user",
                                    "content": (
                                        f"Ticket title: {safe_title}\n"
                                        f"Ticket description: {safe_description}"
                                    ),
                                },
                            ],
                            response_format={"type": "json_object"},
                            temperature=0.2,
                        )
                    except Exception as exc:
                        llm_latency_ms = round(
                            (time.perf_counter() - llm_started) * 1000, 2
                        )
                        error_type = type(exc).__name__
                        span.set_attribute("llm.latency_ms", llm_latency_ms)
                        span.set_attribute("error.type", error_type)
                        span.set_status(Status(StatusCode.ERROR))
                        log_event(
                            "llm.failed",
                            severity=logging.ERROR,
                            model=MODEL,
                            attempt=attempt + 1,
                            error_type=error_type,
                            latency_ms=llm_latency_ms,
                        )
                        raise

                    llm_latency_ms = round(
                        (time.perf_counter() - llm_started) * 1000, 2
                    )
                    span.set_attribute("llm.latency_ms", llm_latency_ms)

                    usage = getattr(completion, "usage", None)
                    token_fields = {}
                    if usage is not None:
                        prompt_tokens = getattr(usage, "prompt_tokens", None)
                        completion_tokens = getattr(usage, "completion_tokens", None)
                        if prompt_tokens is not None:
                            span.set_attribute(
                                "gen_ai.usage.input_tokens", prompt_tokens
                            )
                            token_fields["prompt_tokens"] = prompt_tokens
                        if completion_tokens is not None:
                            span.set_attribute(
                                "gen_ai.usage.output_tokens", completion_tokens
                            )
                            token_fields["completion_tokens"] = completion_tokens

                    span.set_status(Status(StatusCode.OK))
                    log_event(
                        "llm.completed",
                        model=MODEL,
                        latency_ms=llm_latency_ms,
                        **token_fields,
                    )

                content = completion.choices[0].message.content
                if not content:
                    raise ValueError("Empty AI response")

                ai_result = TriageAIOutput.model_validate_json(content)
                elapsed = (time.perf_counter() - started) * 1000
                prompt_tokens, completion_tokens = _usage_counts(completion)

                result = TriageResponse(
                    **ai_result.model_dump(),
                    manual_triage=False,
                    latency_ms=round(elapsed, 2),
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    pii_masked=pii_was_masked,
                )

                write_metrics(
                    elapsed, prompt_tokens, completion_tokens,
                    False, result.category, result.priority,
                )
                return result

            except (ValueError, ValidationError):
                # Malformed/invalid model output should not be retried.
                break
            except Exception:
                # Transient provider/network errors get one retry.
                if attempt == 0:
                    await asyncio.sleep(0.5)

        # Do not expose provider errors or ticket contents to the client.
        elapsed = (time.perf_counter() - started) * 1000
        return _fallback_result(elapsed, pii_masked=pii_was_masked)

    finally:
        await client.close()
