import json
import os
import requests
import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(
    page_title="Pipeline Issue & Cost Connector Agent",
    page_icon="🛰️",
    layout="wide",
)

st.title("Pipeline Issue & Cost Connector Agent")
st.caption("Select a connector. Get only the exact reason, pipeline location, and fix—or unused cost waste.")

# --- Sidebar: Only API Key ---
with st.sidebar:
    st.header("AI Engine")
    gemini_key = st.text_input(
        "Gemini API Key",
        value=st.secrets.get("GEMINI_API_KEY", os.getenv("GEMINI_API_KEY", "")),
        type="password",
    )

# --- 1. Connector Selector (Dynamic Fields) ---
connector = st.selectbox(
    "Connector",
    [
        "🚨 High Alert — Pipeline Failed (GitHub Actions)",
        "🚨 High Alert — Pipeline Failed (Event / Log Message)",
        "💸 Cost Measure — Unused Tables & Waste (Snowflake)",
    ],
)

st.divider()

# ==============================================================================
# CONNECTOR 1: GITHUB ACTIONS FAILURE
# ==============================================================================
if connector == "🚨 High Alert — Pipeline Failed (GitHub Actions)":
    st.subheader("GitHub Actions Connector")
    repo = st.text_input("GitHub Repo (owner/repo)", value="diponkarsinha/join-explosion-simulator")
    gh_token = st.text_input(
        "GitHub Token (optional for private repos)",
        value=st.secrets.get("GITHUB_TOKEN", os.getenv("GITHUB_TOKEN", "")),
        type="password",
    )
    severity = st.selectbox("Alert Level", ["HIGH", "CRITICAL", "MEDIUM"])

    if st.button("Check Pipeline Failure", type="primary"):
        if not gemini_key:
            st.error("Enter your Gemini API Key in the sidebar first.")
            st.stop()

        headers = {"Accept": "application/vnd.github+json"}
        if gh_token:
            headers["Authorization"] = f"Bearer {gh_token}"

        with st.spinner("Scanning GitHub Actions for failures..."):
            runs_res = requests.get(
                f"https://api.github.com/repos/{repo}/actions/runs?per_page=10",
                headers=headers,
                timeout=15,
            )
            if runs_res.status_code != 200:
                st.error(f"GitHub API error ({runs_res.status_code}): {runs_res.text[:200]}")
                st.stop()

            runs = runs_res.json().get("workflow_runs", [])
            failed = [r for r in runs if r.get("conclusion") == "failure"]

            if not failed:
                st.success("No failed pipeline runs found in the last 10 runs.")
                st.stop()

            latest_fail = failed[0]
            jobs_res = requests.get(
                f"https://api.github.com/repos/{repo}/actions/runs/{latest_fail['id']}/jobs",
                headers=headers,
                timeout=15,
            )
            job_details = []
            if jobs_res.status_code == 200:
                for j in jobs_res.json().get("jobs", []):
                    bad_steps = [s["name"] for s in j.get("steps", []) if s.get("conclusion") == "failure"]
                    job_details.append({"job": j["name"], "conclusion": j["conclusion"], "failed_steps": bad_steps})

            context = {
                "severity": severity,
                "repo": repo,
                "workflow_name": latest_fail["name"],
                "branch": latest_fail["head_branch"],
                "failed_at": latest_fail["created_at"],
                "run_url": latest_fail["html_url"],
                "job_details": job_details,
            }

            client = genai.Client(api_key=gemini_key)
            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=f"Diagnose this failed pipeline run:\n{json.dumps(context, indent=2)}",
                config=types.GenerateContentConfig(
                    system_instruction=(
                        "Respond strictly with three concise sections:\n"
                        "1. **Where in the pipeline:** (exact workflow, job, and step)\n"
                        "2. **Reason it failed:** (clear root cause)\n"
                        "3. **How to fix it:** (exact step-by-step fix)\n"
                        "Do not add filler, tables, or extra fluff."
                    )
                ),
            )
            st.error(f"**[{severity} ALERT]** Failure detected in `{latest_fail['name']}`")
            st.markdown(resp.text)

# ==============================================================================
# CONNECTOR 2: UNIVERSAL LOG / ALERT MESSAGE
# ==============================================================================
elif connector == "🚨 High Alert — Pipeline Failed (Event / Log Message)":
    st.subheader("Pipeline Alert Connector")
    col1, col2 = st.columns(2)
    with col1:
        pipeline_stage = st.text_input("Pipeline Stage / Tool", value="Bronze -> Silver (dbt / SQL)")
    with col2:
        alert_level = st.selectbox("Alert Level", ["HIGH", "CRITICAL", "MEDIUM"])

    error_log = st.text_area(
        "Paste Error Message / Alert Log",
        placeholder="Example: SQL compilation error: Object 'RAW.ORDERS' does not exist or not authorized.",
        height=160,
    )

    if st.button("Diagnose Alert", type="primary"):
        if not gemini_key:
            st.error("Enter your Gemini API Key in the sidebar first.")
            st.stop()
        if not error_log.strip():
            st.warning("Paste an error message or alert log first.")
            st.stop()

        with st.spinner("Analyzing failure..."):
            client = genai.Client(api_key=gemini_key)
            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=f"Alert Level: {alert_level}\nStage: {pipeline_stage}\nError:\n{error_log}",
                config=types.GenerateContentConfig(
                    system_instruction=(
                        "Respond strictly with three concise sections:\n"
                        "1. **Where in the pipeline:** (exact stage, object, or step)\n"
                        "2. **Reason it failed:** (clear root cause)\n"
                        "3. **How to fix it:** (exact fix or SQL/command)\n"
                        "No filler, no CSV talk, no unnecessary intro."
                    )
                ),
            )
            st.error(f"**[{alert_level} ALERT]** Diagnosis for `{pipeline_stage}`")
            st.markdown(resp.text)

# ==============================================================================
# CONNECTOR 3: COST MEASURE (UNUSED TABLES & WASTE)
# ==============================================================================
elif connector == "💸 Cost Measure — Unused Tables & Waste (Snowflake)":
    st.subheader("Cost Measure Connector (Unused Tables & Idle Spend)")
    col1, col2 = st.columns(2)
    with col1:
        unused_days = st.number_input("Unused Threshold (Days with No Queries)", min_value=7, value=30, step=7)
        credit_price = st.number_input("Cost per Credit ($)", min_value=0.5, value=3.0, step=0.5)
    with col2:
        target_schema = st.text_input("Schema / Database to Scan (optional)", placeholder="ANALYTICS.GOLD")
        storage_rate = st.number_input("Storage Cost per TB / Month ($)", min_value=1.0, value=23.0, step=1.0)

    if st.button("Generate Cost-Cutting Check", type="primary"):
        if not gemini_key:
            st.error("Enter your Gemini API Key in the sidebar first.")
            st.stop()

        scope = f"schema/database `{target_schema}`" if target_schema else "all schemas"
        prompt = (
            f"We want to cut Snowflake cost in {scope}. "
            f"Unused threshold: {unused_days} days. Credit price: ${credit_price}. "
            f"Storage cost: ${storage_rate}/TB/month. "
            "Give the exact SQL to find the most unused tables with their storage cost, "
            "which warehouse/pipeline is wasting credits, and the exact safe cleanup SQL."
        )

        with st.spinner("Preparing cost audit & cleanup plan..."):
            client = genai.Client(api_key=gemini_key)
            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=(
                        "Respond strictly with three concise sections:\n"
                        "1. **Where cost is leaking:** (what to check first)\n"
                        "2. **Query to find unused tables & waste:** (clean, ready-to-run Snowflake SQL)\n"
                        "3. **How to cut the cost:** (safe cleanup SQL like lowering retention / TRANSIENT / suspending idle warehouse)\n"
                        "No filler, no CSV talk."
                    )
                ),
            )
            st.markdown(resp.text)
