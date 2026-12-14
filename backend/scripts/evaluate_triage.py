import csv
import getpass
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE_URL = "http://127.0.0.1:8001"
OUTPUT_DIR = Path("evaluation_results")
OUTPUT_DIR.mkdir(exist_ok=True)

CATEGORIES = {
    "Account Access", "Hardware", "Software",
    "Network", "Email", "Other"
}
PRIORITIES = {"Low", "Medium", "High"}

TICKETS = [
    ("Account Access", "Cannot log in to employee portal",
     "The portal rejects my password even after resetting it."),
    ("Account Access", "MFA verification not working",
     "The authentication code is not accepted when signing in."),
    ("Account Access", "Account locked",
     "My account was locked after several failed login attempts."),
    ("Account Access", "Need password reset",
     "I forgot my password and cannot access my company account."),

    ("Hardware", "Laptop screen flickering",
     "My laptop display keeps flickering during normal use."),
    ("Hardware", "Keyboard keys not responding",
     "Several keys on my physical keyboard have stopped working."),
    ("Hardware", "Printer paper jam",
     "The office printer is showing a paper jam error."),

    ("Software", "Application crashes on startup",
     "The desktop application closes immediately after opening."),
    ("Software", "Install software update",
     "I need help installing the latest version of the approved application."),
    ("Software", "Excel formula error",
     "Excel displays an error when I calculate spreadsheet formulas."),
    ("Software", "Browser extension malfunction",
     "The approved browser extension is not loading correctly."),

    ("Network", "Office Wi-Fi disconnected",
     "My laptop cannot connect to the office wireless network."),
    ("Network", "VPN connection fails",
     "The company VPN disconnects whenever I try to connect."),
    ("Network", "Slow network connection",
     "Internet access is extremely slow across my workstation."),

    ("Email", "Outlook not receiving messages",
     "New emails are not appearing in my Outlook inbox."),
    ("Email", "Email delivery failure",
     "Messages sent from my company mailbox are bouncing back."),
    ("Email", "Shared mailbox access",
     "I cannot open the shared departmental mailbox."),

    ("Other", "Request office access card",
     "I need a replacement building access card."),
    ("Other", "Question about office parking",
     "Please explain the employee parking registration process."),
    ("Other", "Request general IT assistance",
     "I need guidance about an issue that does not fit another category."),
]


def request_json(url, data=None, headers=None):
    headers = headers or {}
    body = None

    if data is not None:
        if headers.get("Content-Type") == "application/x-www-form-urlencoded":
            body = urllib.parse.urlencode(data).encode("utf-8")
        else:
            body = json.dumps(data).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=body,
        headers=headers,
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=40) as response:
            return response.status, json.loads(response.read().decode())
    except urllib.error.HTTPError as error:
        detail = error.read().decode(errors="replace")
        raise RuntimeError(f"HTTP {error.code}: {detail}") from error


def main():
    print("20-ticket AI triage evaluation")
    print("Enter the same login credentials used by the ticket application.")

    username = input("Username: ").strip()
    password = getpass.getpass("Password: ")

    status, login = request_json(
        f"{BASE_URL}/token",
        data={"username": username, "password": password},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )

    token = login["access_token"]
    print("\nLogin successful. Starting evaluation...\n")

    results = []

    for index, (expected, title, description) in enumerate(TICKETS, 1):
        started = time.perf_counter()

        try:
            _status, result = request_json(
                f"{BASE_URL}/ai/triage",
                data={"title": title, "description": description},
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {token}",
                },
            )

            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)

            valid = (
                result.get("category") in CATEGORIES
                and result.get("priority") in PRIORITIES
                and isinstance(result.get("suggested_reply"), str)
                and len(result["suggested_reply"]) >= 5
                and isinstance(result.get("manual_triage"), bool)
            )

            predicted = result.get("category", "")
            correct = valid and predicted == expected

            row = {
                "ticket_number": index,
                "title": title,
                "expected_category": expected,
                "predicted_category": predicted,
                "priority": result.get("priority", ""),
                "category_correct": correct,
                "structured_output_valid": valid,
                "manual_triage": result.get("manual_triage", False),
                "latency_ms": result.get("latency_ms", elapsed_ms),
                "prompt_tokens": result.get("prompt_tokens", 0),
                "completion_tokens": result.get("completion_tokens", 0),
                "pii_masked": result.get("pii_masked", False),
                "error": "",
            }

        except Exception as error:
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            row = {
                "ticket_number": index,
                "title": title,
                "expected_category": expected,
                "predicted_category": "",
                "priority": "",
                "category_correct": False,
                "structured_output_valid": False,
                "manual_triage": False,
                "latency_ms": elapsed_ms,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "pii_masked": False,
                "error": str(error),
            }

        results.append(row)

        print(
            f"{index:02}/20 | Expected: {expected:14} | "
            f"Predicted: {row['predicted_category']:14} | "
            f"Valid: {row['structured_output_valid']} | "
            f"Latency: {row['latency_ms']} ms"
        )

        time.sleep(0.3)

    csv_path = OUTPUT_DIR / "triage_evaluation.csv"
    json_path = OUTPUT_DIR / "triage_evaluation_summary.json"

    with csv_path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)

    total = len(results)
    correct = sum(row["category_correct"] for row in results)
    valid = sum(row["structured_output_valid"] for row in results)
    fallbacks = sum(row["manual_triage"] for row in results)
    prompt_tokens = sum(row["prompt_tokens"] for row in results)
    completion_tokens = sum(row["completion_tokens"] for row in results)
    latency_values = [row["latency_ms"] for row in results]

    summary = {
        "total_tickets": total,
        "category_accuracy_percent": round(correct / total * 100, 2),
        "structured_output_reliability_percent": round(valid / total * 100, 2),
        "manual_fallback_count": fallbacks,
        "average_latency_ms": round(sum(latency_values) / total, 2),
        "total_prompt_tokens": prompt_tokens,
        "total_completion_tokens": completion_tokens,
        "total_tokens": prompt_tokens + completion_tokens,
        "failed_requests": sum(bool(row["error"]) for row in results),
    }

    json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("\n--- EVALUATION SUMMARY ---")
    for key, value in summary.items():
        print(f"{key}: {value}")

    print(f"\nCSV evidence: {csv_path.resolve()}")
    print(f"Summary evidence: {json_path.resolve()}")


if __name__ == "__main__":
    main()
