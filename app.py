import json
import os
import pandas as pd
import requests
import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(
    page_title="Universal Pipeline & Alert Agent",
    page_icon="🛰️",
    layout="wide",
)

st.title("Universal Pipeline, Log & Alert Agent")
st.caption("Connect GitHub Actions, structured pipeline logs, and webhooks in one place. Powered by Gemini.")

LOG_FILE = "logs/pipeline_events.jsonl"

# --- Sidebar: Universal Connectors ---
with st.sidebar:
    st.header("1. AI & Repo Connectors")
    gemini_key = st.text_input(
        "Gemini API Key",
        value=st.secrets.get("GEMINI_API_KEY", os.getenv("GEMINI_API_KEY", "")),
        type="password",
    )
    repo = st.text_input("GitHub Repo (owner/repo)", value="diponkarsinha/join-explosion-simulator")
    gh_token = st.text_input(
        "GitHub Token (optional)",
        value=st.secrets.get("GITHUB_TOKEN", os.getenv("GITHUB_TOKEN", "")),
        type="password",
    )

    st.header("2. Alert Webhook (Optional)")
    webhook_url = st.text_input(
        "Discord / Slack Webhook URL",
        value=st.secrets.get("ALERT_WEBHOOK_URL", os.getenv("ALERT_WEBHOOK_URL", "")),
        type="password",
    )

def _gh_headers():
    h = {"Accept": "application/vnd.github+json"}
    if gh_token:
        h["Authorization"] = f"Bearer {gh_token}"
    return h

# --- Read-Only Connector Tools for Gemini ---
def get_github_workflow_runs(limit: int = 10) -> dict:
    """Fetch the latest GitHub Actions workflow runs and statuses."""
    url = f"https://api.github.com/repos/{repo}/actions/runs?per_page={limit}"
    r = requests.get(url, headers=_gh_headers(), timeout=15)
    if r.status_code != 200:
        return {"error": f"GitHub API {r.status_code}: {r.text[:200]}"}
    runs = r.json().get("workflow_runs", [])
    return {
        "repo": repo,
        "runs": [
            {
                "id": run["id"],
                "name": run["name"],
                "status": run["status"],
                "conclusion": run["conclusion"],
                "branch": run["head_branch"],
                "created_at": run["created_at"],
                "url": run["html_url"],
            }
            for run in runs
        ],
    }

def get_github_failed_jobs(run_id: int) -> dict:
    """Inspect step-level failure details for a specific GitHub Actions run ID."""
    url = f"https://api.github.com/repos/{repo}/actions/runs/{run_id}/jobs"
    r = requests.get(url, headers=_gh_headers(), timeout=15)
    if r.status_code != 200:
        return {"error": f"GitHub API {r.status_code}: {r.text[:200]}"}
    return {
        "run_id": run_id,
        "jobs": [
            {
                "name": j["name"],
                "conclusion": j["conclusion"],
                "failed_steps": [s["name"] for s in j.get("steps", []) if s.get("conclusion") == "failure"],
            }
            for j in r.json().get("jobs", [])
        ],
    }

def read_universal_event_logs(limit: int = 30) -> dict:
    """Read structured pipeline events logged via universal_alert.py from logs/pipeline_events.jsonl."""
    if not os.path.exists(LOG_FILE):
        return {"events": [], "note": "No events logged yet."}
    with open(LOG_FILE, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip()]
    events = [json.loads(line) for line in lines[-limit:]]
    return {"total_returned": len(events), "events": events}

# --- Main Tabs ---
tab_chat, tab_logs, tab_alert = st.tabs(["🤖 AI Agent Chat", "📄 Universal Log Feed", "🚨 Test Alert Trigger"])

with tab_logs:
    st.subheader("Live Universal Event Feed (`logs/pipeline_events.jsonl`)")
    if os.path.exists(LOG_FILE):
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            data = [json.loads(line) for line in f if line.strip()]
        if data:
            df = pd.DataFrame(data).sort_values("timestamp", ascending=False)
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("Log file exists but has no events yet.")
    else:
        st.info("No local events yet. Run `python universal_alert.py` or trigger a test alert in the next tab.")

    uploaded = st.file_uploader("Or upload any external log file (.log, .txt, .json, .csv)", type=["log", "txt", "json", "csv"])
    if uploaded:
        st.text_area("Uploaded Log Preview", uploaded.getvalue().decode("utf-8", errors="replace")[:5000], height=220)

with tab_alert:
    st.subheader("Send a Test Alert to Your Webhook")
    job_name = st.text_input("Job Name", value="nightly_dbt_build")
    status = st.selectbox("Status", ["FAILURE", "ERROR", "WARNING", "SUCCESS"])
    msg = st.text_area("Message / Error Details", value="Join explosion detected in stg_orders (row count jumped 8.4x).")
    if st.button("Fire Webhook Alert", type="primary"):
        if not webhook_url:
            st.warning("Add a Discord or Slack Webhook URL in the sidebar first.")
        else:
            payload = {"content": f"🚨 **[{status}] {job_name}**\n{msg}"}
            res = requests.post(webhook_url, json=payload, timeout=10)
            if res.status_code in (200, 204):
                st.success("Alert sent successfully!")
            else:
                st.error(f"Webhook returned HTTP {res.status_code}: {res.text[:200]}")

with tab_chat:
    if "messages" not in st.session_state:
        st.session_state.messages = []

    for m in st.session_state.messages:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])

    prompt = st.chat_input("Ask: 'Check my GitHub runs' or 'Any failures in my universal logs?'")
    if prompt:
        if not gemini_key:
            st.error("Enter your Gemini API Key in the sidebar (or Streamlit Secrets).")
            st.stop()

        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        client = genai.Client(api_key=gemini_key)
        with st.chat_message("assistant"):
            with st.spinner("Checking connected sources..."):
                response = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=(
                            "You are a concise Data Engineering Observability & Alert Agent. "
                            "Use the read-only tools to inspect GitHub Actions runs, diagnose failed jobs, "
                            "and read structured events from the universal event log. Always give exact "
                            "timestamps, root causes, and concrete next steps."
                        ),
                        tools=[get_github_workflow_runs, get_github_failed_jobs, read_universal_event_logs],
                    ),
                )
                answer = response.text or "No response generated."
                st.markdown(answer)
                st.session_state.messages.append({"role": "assistant", "content": answer})
