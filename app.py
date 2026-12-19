import json
import os
import requests
import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(
    page_title="NEXUS // Pipeline & Cost Connector",
    page_icon="🛰️",
    layout="wide",
)

# --- SCI-FI HUD CSS ---
st.markdown(
    """
    <style>
    .stApp {
        background: radial-gradient(circle at top, #0a192f 0%, #020813 55%, #000000 100%);
        color: #e6f1ff;
    }
    .nexus-header {
        border: 1px solid rgba(0, 240, 255, 0.35);
        background: linear-gradient(90deg, rgba(0, 240, 255, 0.08), rgba(138, 43, 226, 0.06));
        padding: 18px 24px;
        border-radius: 12px;
        margin-bottom: 20px;
        box-shadow: 0 0 24px rgba(0, 240, 255, 0.12);
    }
    .nexus-title {
        font-family: monospace;
        font-size: 1.7rem;
        letter-spacing: 0.14em;
        color: #00f0ff;
        margin: 0;
    }
    .nexus-sub {
        font-family: monospace;
        font-size: 0.85rem;
        color: #8892b0;
        margin-top: 4px;
    }
    .module-card {
        border: 1px solid rgba(0, 240, 255, 0.28);
        background: rgba(10, 25, 47, 0.65);
        border-radius: 10px;
        padding: 16px;
        margin-bottom: 10px;
        transition: 0.2s ease;
    }
    .module-card-active {
        border: 1px solid #00f0ff;
        box-shadow: 0 0 18px rgba(0, 240, 255, 0.25);
        background: rgba(0, 240, 255, 0.09);
    }
    .badge-ok { color: #00ff9d; font-family: monospace; font-size: 0.78rem; }
    .badge-warn { color: #ffbe0b; font-family: monospace; font-size: 0.78rem; }
    .badge-alert { color: #ff4d6d; font-family: monospace; font-size: 0.78rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

# --- HEADER ---
st.markdown(
    """
    <div class="nexus-header">
        <div class="nexus-title">◈ NEXUS // PIPELINE DIAGNOSTIC MATRIX</div>
        <div class="nexus-sub">MODULAR CONNECTOR HUB · REAL-TIME FAILURE ISOLATION & COST LEAK RADAR</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- SIDEBAR ---
with st.sidebar:
    st.markdown("### `CORE ENGINE`")
    gemini_key = st.text_input(
        "Gemini API Key",
        value=st.secrets.get("GEMINI_API_KEY", os.getenv("GEMINI_API_KEY", "")),
        type="password",
    )
    st.markdown("---")
    st.markdown(
        "<span class='badge-ok'>● AI ENGINE: STANDBY</span><br>"
        "<span class='badge-ok'>● CSV MODULE: DISABLED</span>",
        unsafe_allow_html=True,
    )

# --- SESSION STATE FOR SELECTED CONNECTOR ---
if "active_connector" not in st.session_state:
    st.session_state.active_connector = "github"

# --- SEPARATE SCI-FI CONNECTOR MODULE CARDS ---
c1, c2, c3 = st.columns(3)

with c1:
    cls = "module-card module-card-active" if st.session_state.active_connector == "github" else "module-card"
    st.markdown(
        f"""
        <div class="{cls}">
            <div class="badge-alert">● NODE 01 // HIGH ALERT</div>
            <h4 style="margin:6px 0; color:#e6f1ff;">GitHub Actions</h4>
            <p style="font-size:0.82rem; color:#8892b0; margin:0;">
                Scan live workflow failures, isolate the exact step, and output the fix.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("ACTIVATE NODE 01", use_container_width=True, key="btn_gh"):
        st.session_state.active_connector = "github"
        st.rerun()

with c2:
    cls = "module-card module-card-active" if st.session_state.active_connector == "alert_log" else "module-card"
    st.markdown(
        f"""
        <div class="{cls}">
            <div class="badge-warn">● NODE 02 // ALERT LOG</div>
            <h4 style="margin:6px 0; color:#e6f1ff;">Event / Error Signal</h4>
            <p style="font-size:0.82rem; color:#8892b0; margin:0;">
                Paste any pipeline error signal to get exact location, root cause, and fix.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("ACTIVATE NODE 02", use_container_width=True, key="btn_log"):
        st.session_state.active_connector = "alert_log"
        st.rerun()

with c3:
    cls = "module-card module-card-active" if st.session_state.active_connector == "cost" else "module-card"
    st.markdown(
        f"""
        <div class="{cls}">
            <div class="badge-ok">● NODE 03 // COST RADAR</div>
            <h4 style="margin:6px 0; color:#e6f1ff;">Snowflake Waste Scan</h4>
            <p style="font-size:0.82rem; color:#8892b0; margin:0;">
                Switch parameters to isolate unused tables, idle credits, and cleanup SQL.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("ACTIVATE NODE 03", use_container_width=True, key="btn_cost"):
        st.session_state.active_connector = "cost"
        st.rerun()

st.divider()

# ==============================================================================
# NODE 01: GITHUB ACTIONS CONNECTOR
# ==============================================================================
if st.session_state.active_connector == "github":
    st.markdown("### `NODE 01 // GITHUB ACTIONS FAILURE SCANNER`")
    col_a, col_b, col_c = st.columns([2, 2, 1])
    with col_a:
        repo = st.text_input("Target Repository", value="diponkarsinha/join-explosion-simulator")
    with col_b:
        gh_token = st.text_input(
            "GitHub Token (optional)",
            value=st.secrets.get("GITHUB_TOKEN", os.getenv("GITHUB_TOKEN", "")),
            type="password",
        )
    with col_c:
        severity = st.selectbox("Alert Level", ["CRITICAL", "HIGH", "MEDIUM"])

    if st.button("EXECUTE SCAN", type="primary"):
        if not gemini_key:
            st.error("Enter your Gemini API Key in the sidebar first.")
            st.stop()

        headers = {"Accept": "application/vnd.github+json"}
        if gh_token:
            headers["Authorization"] = f"Bearer {gh_token}"

        with st.spinner("Scanning GitHub Actions telemetry..."):
            runs_res = requests.get(
                f"https://api.github.com/repos/{repo}/actions/runs?per_page=10",
                headers=headers,
                timeout=15,
            )
            if runs_res.status_code != 200:
                st.error(f"API Error ({runs_res.status_code}): {runs_res.text[:200]}")
                st.stop()

            runs = runs_res.json().get("workflow_runs", [])
            failed = [r for r in runs if r.get("conclusion") == "failure"]

            if not failed:
                st.success("ALL SYSTEMS NOMINAL // No failed runs in the last 10 executions.")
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

            payload = {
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
                contents=f"Diagnose this failed pipeline run:\n{json.dumps(payload, indent=2)}",
                config=types.GenerateContentConfig(
                    system_instruction=(
                        "Respond strictly with three concise sections:\n"
                        "1. **Where in the pipeline:** (exact workflow, job, and step)\n"
                        "2. **Reason it failed:** (clear root cause)\n"
                        "3. **How to fix it:** (exact step-by-step fix)\n"
                        "No filler, no CSV or table talk."
                    )
                ),
            )
            st.error(f"[{severity} ALERT] Failure isolated in `{latest_fail['name']}`")
            st.markdown(resp.text)

# ==============================================================================
# NODE 02: EVENT / ALERT LOG CONNECTOR
# ==============================================================================
elif st.session_state.active_connector == "alert_log":
    st.markdown("### `NODE 02 // EVENT & ERROR SIGNAL DECODER`")
    col_a, col_b = st.columns([2, 1])
    with col_a:
        pipeline_stage = st.text_input("Pipeline Stage / Layer", value="Bronze -> Silver (dbt / SQL)")
    with col_b:
        alert_level = st.selectbox("Alert Level", ["CRITICAL", "HIGH", "MEDIUM"])

    error_log = st.text_area(
        "Signal / Error Log",
        placeholder="Paste error text: e.g. SQL compilation error: Object 'RAW.ORDERS' does not exist or not authorized.",
        height=150,
    )

    if st.button("DECODE SIGNAL", type="primary"):
        if not gemini_key:
            st.error("Enter your Gemini API Key in the sidebar first.")
            st.stop()
        if not error_log.strip():
            st.warning("Paste an error signal first.")
            st.stop()

        with st.spinner("Isolating root cause..."):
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
                        "No filler."
                    )
                ),
            )
            st.error(f"[{alert_level} ALERT] Signal decoded for `{pipeline_stage}`")
            st.markdown(resp.text)

# ==============================================================================
# NODE 03: SNOWFLAKE COST RADAR
# ==============================================================================
elif st.session_state.active_connector == "cost":
    st.markdown("### `NODE 03 // SNOWFLAKE COST & UNUSED TABLE RADAR`")
    col_a, col_b = st.columns(2)
    with col_a:
        unused_days = st.number_input("Unused Threshold (Days)", min_value=7, value=30, step=7)
        credit_price = st.number_input("Cost per Credit ($)", min_value=0.5, value=3.0, step=0.5)
    with col_b:
        target_schema = st.text_input("Target Schema / Database (optional)", placeholder="ANALYTICS.GOLD")
        storage_rate = st.number_input("Storage Rate ($ / TB / Month)", min_value=1.0, value=23.0, step=1.0)

    if st.button("LAUNCH COST SCAN", type="primary"):
        if not gemini_key:
            st.error("Enter your Gemini API Key in the sidebar first.")
            st.stop()

        scope = f"`{target_schema}`" if target_schema else "all schemas"
        prompt = (
            f"Analyze Snowflake cost leaks in {scope}. "
            f"Unused threshold: {unused_days} days. Credit price: ${credit_price}. "
            f"Storage cost: ${storage_rate}/TB/month. "
            "Provide the exact SQL to identify the most unused tables with estimated monthly cost, "
            "the biggest idle warehouse credit burn, and safe cleanup SQL."
        )

        with st.spinner("Generating cost-leak radar SQL..."):
            client = genai.Client(api_key=gemini_key)
            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=(
                        "Respond strictly with three concise sections:\n"
                        "1. **Where cost is leaking:** (what to check first)\n"
                        "2. **Query to find unused tables & waste:** (ready-to-run Snowflake SQL)\n"
                        "3. **How to cut the cost:** (safe cleanup SQL like lowering retention / TRANSIENT / suspending idle warehouse)\n"
                        "No filler."
                    )
                ),
            )
            st.markdown(resp.text)
