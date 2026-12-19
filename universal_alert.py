import json
import os
from datetime import datetime, timezone
import requests

LOG_FILE = "logs/pipeline_events.jsonl"

def log_event(source: str, job_name: str, status: str, message: str, cost_est: float = 0.0):
    """
    Universal event logger. Call this from ANY pipeline (GitHub Actions, dbt, Python, Airflow).
    Appends a structured JSON line to logs/pipeline_events.jsonl and triggers a webhook on failure.
    """
    os.makedirs("logs", exist_ok=True)
    event = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": source,
        "job_name": job_name,
        "status": status.upper(),
        "message": message,
        "cost_est_usd": cost_est,
    }

    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(event) + "\n")

    webhook_url = os.getenv("ALERT_WEBHOOK_URL", "").strip()
    if status.upper() in {"FAILURE", "ERROR", "CRITICAL"} and webhook_url:
        payload = {
            "content": (
                f"🚨 **Pipeline Alert [{status.upper()}]**\n"
                f"**Source:** {source} | **Job:** {job_name}\n"
                f"**Time (UTC):** {event['timestamp']}\n"
                f"**Details:** {message}"
            )
        }
        try:
            requests.post(webhook_url, json=payload, timeout=10)
        except Exception as e:
            print(f"Webhook delivery failed: {e}")

    return event

if __name__ == "__main__":
    # Quick test when run directly
    ev = log_event(
        source=os.getenv("EVENT_SOURCE", "github_actions"),
        job_name=os.getenv("JOB_NAME", "manual_test"),
        status=os.getenv("JOB_STATUS", "SUCCESS"),
        message=os.getenv("JOB_MESSAGE", "Universal connector test event logged."),
    )
    print(f"Logged event: {ev}")
