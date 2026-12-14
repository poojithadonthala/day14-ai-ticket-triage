import argparse
import json
import os
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

DEFAULT_LOG_PATH = Path(__file__).resolve().parent.parent / "logs" / "triage_metrics.jsonl"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Summarize daily AI triage metrics from the JSONL metrics log. "
            "Cost values are estimates based on configured per-million-token rates."
        )
    )
    parser.add_argument(
        "--date",
        default=datetime.now(UTC).date().isoformat(),
        help="UTC date to summarize (YYYY-MM-DD). Default: today in UTC.",
    )
    parser.add_argument(
        "--log-path",
        default=os.getenv("LOG_PATH", str(DEFAULT_LOG_PATH)),
        help="Path to triage_metrics.jsonl. Default: LOG_PATH env or backend/logs/triage_metrics.jsonl.",
    )
    return parser.parse_args()


def load_records(log_path: Path, target_date: str) -> list[dict]:
    if not log_path.exists():
        return []

    records: list[dict] = []
    with log_path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                print(f"WARNING: skipping invalid JSON at {log_path}:{line_number}")
                continue

            timestamp = record.get("timestamp")
            if not isinstance(timestamp, str):
                continue
            try:
                record_date = datetime.fromisoformat(timestamp).date().isoformat()
            except ValueError:
                continue
            if record_date == target_date:
                records.append(record)
    return records


def parse_rate(name: str) -> float | None:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return None
    try:
        value = float(raw)
    except ValueError as exc:
        raise SystemExit(f"{name} must be a number (USD per 1M tokens): {raw!r}") from exc
    if value < 0:
        raise SystemExit(f"{name} must not be negative: {raw!r}")
    return value


def format_cost(value: float | None) -> str:
    if value is None:
        return "unavailable (set TRIAGE_INPUT_COST_PER_MILLION_USD and TRIAGE_OUTPUT_COST_PER_MILLION_USD)"
    return f"${value:.6f} USD (estimate)"


def main() -> None:
    args = parse_args()
    try:
        target_date = datetime.strptime(args.date, "%Y-%m-%d").date().isoformat()
    except ValueError as exc:
        raise SystemExit("--date must be in YYYY-MM-DD format") from exc

    log_path = Path(args.log_path)
    records = load_records(log_path, target_date)

    request_count = len(records)
    fallback_count = sum(1 for r in records if bool(r.get("manual_triage")))
    error_or_fallback_count = fallback_count  # JSONL records fallback/manual triage outcomes; no separate error field is stored.
    avg_latency_ms = (
        sum(float(r.get("latency_ms", 0) or 0) for r in records) / request_count
        if request_count
        else 0.0
    )
    prompt_tokens = sum(int(r.get("prompt_tokens", 0) or 0) for r in records)
    completion_tokens = sum(int(r.get("completion_tokens", 0) or 0) for r in records)
    total_tokens = sum(int(r.get("total_tokens", prompt_tokens + completion_tokens) or 0) for r in records)

    input_rate = parse_rate("TRIAGE_INPUT_COST_PER_MILLION_USD")
    output_rate = parse_rate("TRIAGE_OUTPUT_COST_PER_MILLION_USD")
    estimated_cost = None
    if input_rate is not None and output_rate is not None:
        estimated_cost = (prompt_tokens / 1_000_000) * input_rate + (
            completion_tokens / 1_000_000
        ) * output_rate

    categories = Counter(str(r.get("category", "unknown")) for r in records)
    priorities = Counter(str(r.get("priority", "unknown")) for r in records)

    print("AI Triage Daily Metrics Report")
    print("==============================")
    print(f"Date (UTC): {target_date}")
    print(f"Log source: {log_path}")
    print(f"Request count: {request_count}")
    print(f"Errors/fallbacks (manual_triage=true): {error_or_fallback_count}")
    print(f"Average latency: {avg_latency_ms:.2f} ms")
    print(f"Input/prompt tokens: {prompt_tokens}")
    print(f"Output/completion tokens: {completion_tokens}")
    print(f"Total tokens: {total_tokens}")
    print("Estimated daily LLM cost (ESTIMATE ONLY): " + format_cost(estimated_cost))
    print("Cost calculation: (prompt_tokens/1,000,000 * input_cost_per_million_usd) + (completion_tokens/1,000,000 * output_cost_per_million_usd)")
    print("Pricing note: no provider pricing is hardcoded; configure rates explicitly via environment variables.")

    if request_count:
        print("Category counts: " + ", ".join(f"{k}={v}" for k, v in sorted(categories.items())))
        print("Priority counts: " + ", ".join(f"{k}={v}" for k, v in sorted(priorities.items())))
    else:
        print("No triage metrics records found for the selected UTC date.")


if __name__ == "__main__":
    main()
