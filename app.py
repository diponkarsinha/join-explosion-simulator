import json
import os
import requests
import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(
    page_title="Connector Studio",
    page_icon="◈",
    layout="wide",
)

# --- MODERN MINIMALIST DESIGN SYSTEM ---
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    }
    .stApp {
        background-color: #FAFAFA;
        color: #111827;
    }
    .studio-header {
        padding: 8px 0 20px 0;
        border-bottom: 1px solid #E5E7EB;
        margin-bottom: 24px;
    }
    .studio-title {
        font-size: 1.5rem;
        font-weight: 600;
        letter-spacing: -0.02em;
        color: #111827;
        margin: 0;
    }
    .studio-sub {
        font-size: 0.9rem;
        color: #6B7280;
        margin-top: 4px;
    }
    .conn-tile {
        background: #FFFFFF;
        border: 1px solid #E5E7EB;
        border-radius: 12px;
        padding: 16px 18px;
        margin-bottom: 8px;
        transition: all 0.15s ease;
    }
    .conn-tile-active {
        background: #FFFFFF;
        border: 1.5px solid #111827;
        box-shadow: 0 4px 14px rgba(17, 24, 39, 0.06);
    }
    .conn-symbol {
        font-size: 1.25rem;
        display: inline-block;
        width: 34px;
        height: 34px;
        line-height: 34px;
        text-align: center;
        border-radius: 8px;
        background: #F3F4F6;
        margin-right: 10px;
    }
    .conn-name {
        font-weight: 600;
        font-size: 0.95rem;
        color: #111827;
    }
    .conn-meta {
        font-size: 0.78rem;
        color: #6B7280;
        margin-top: 6px;
    }
    .status-dot {
        display: inline-block;
        width: 7px;
        height: 7px;
        border-radius: 50%;
        background: #10B981;
        margin-right: 6px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# --- CATALOG OF AVAILABLE CONNECTOR TYPES ---
CONNECTOR_CATALOG = {
    "GitHub Actions": {"symbol": "⚡", "desc": "Workflow failure & step isolation"},
    "Event / Error Signal": {"symbol": "◎", "desc": "Root-cause decoder for any error log"},
    "Snowflake Cost Radar": {"symbol": "◇", "desc": "Unused tables & idle credit scan"},
}

# --- SESSION STATE ---
if "connectors" not in st.session_state:
    st.session_state.connectors = []
if "active_id" not in st.session_state:
    st.session_state.active_id = None

# --- SIDEBAR: CORE ENGINE + ADD CONNECTOR ---
with st.sidebar:
    st.markdown("#### Engine")
    gemini_key = st.text_input(
        "Gemini API Key",
        value=st.secrets.get("GEMINI_API_KEY", os.getenv("GEMINI_API_KEY", "")),
        type="password",
    )

    st.divider()
    st.markdown("#### + Add Connector")
    with st.form("add_connector_form", clear_on_submit=True):
        c_type = st.selectbox("Type", list(CONNECTOR_CATALOG.keys()))
        c_name = st.text_input("Display Name", placeholder="e.g., Prod Pipeline")
        submitted = st.form_submit_button("Connect", use_container_width=True, type="primary")
        if submitted:
            clean_name = c_name.strip() or c_type
            new_id = f"{len(st.session_state.connectors) + 1}_{clean_name.lower().replace(' ', '_')}"
            st.session_state.connectors.append(
                {
                    "id": new_id,
                    "name": clean_name,
                    "type": c_type,
                    "symbol": CONNECTOR_CATALOG[c_type]["symbol"],
                }
            )
            st.session_state.active_id = new_id
            st.rerun()

# --- HEADER ---
st.markdown(
    """
    <div class="studio-header">
        <div class="studio-title">Connectors</div>
        <div class="studio-sub">Add a connector from the sidebar. Each connection creates its own workspace.</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- EMPTY STATE ---
if not st.session_state.connectors:
    st.info("No connectors yet. Open the **sidebar** and click **Connect** to create your first connector.")
    st.stop()

# --- INDIVIDUAL CONNECTOR TILES (SYMBOL + NAME) ---
cols = st.columns(min(4, max(1, len(st.session_state.connectors))))
for idx, conn in enumerate(st.session_state.connectors):
    with cols[idx % len(cols)]:
        is_active = st.session_state.active_id == conn["id"]
        tile_cls = "conn-tile conn-tile-active" if is_active else "conn-tile"
        st.markdown(
            f"""
            <div class="{tile_cls}">
                <div>
                    <span class="conn-symbol">{conn['symbol']}</span>
                    <span class="conn-name">{conn['name']}</span>
                </div>
                <div class="conn-meta"><span class="status-dot"></span>{conn['type']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Open", key=f"open_{conn['id']}", use_container_width=True):
            st.session_state.active_id = conn["id"]
            st.rerun()

st.divider()

# --- ACTIVE CONNECTOR WORKSPACE ---
active = next((c for c in st.session_state.connectors if c["id"] == st.session_state.active_id), st.session_state.connectors[0])

top_l, top_r = st.columns([5, 1])
with top_l:
    st.markdown(f"### {active['symbol']}  {active['name']}")
    st.caption(active["type"])
with top_r:
    if st.button("Remove", key=f"rm_{active['id']}"):
        st.session_state.connectors = [c for c in st.session_state.connectors if c["id"] != active["id"]]
        st.session_state.active_id = st.session_state.connectors[0]["id"] if st.session_state.connectors else None
        st.rerun()

# ==============================================================================
# TYPE 1: GITHUB ACTIONS
# ==============================================================================
if active["type"] == "GitHub Actions":
    c1, c2, c3 = st.columns([2, 2, 1])
    with c1:
        repo = st.text_input("Repository", value="diponkarsinha/join-explosion-simulator", key=f"repo_{active['id']}")
    with c2:
        gh_token = st.text_input(
            "GitHub Token (optional)",
            value=st.secrets.get("GITHUB_TOKEN", os.getenv("GITHUB_TOKEN", "")),
            type="password",
            key=f"tok_{active['id']}",
        )
    with c3:
        severity = st.selectbox("Alert Level", ["HIGH", "CRITICAL", "MEDIUM"], key=f"sev_{active['id']}")

    if st.button("Run Check", type="primary", key=f"run_{active['id']}"):
        if not gemini_key:
            st.error("Add your Gemini API Key in the sidebar first.")
            st.stop()

        headers = {"Accept": "application/vnd.github+json"}
        if gh_token:
            headers["Authorization"] = f"Bearer {gh_token}"

        with st.spinner("Checking workflow runs..."):
            r = requests.get(f"https://api.github.com/repos/{repo}/actions/runs?per_page=10", headers=headers, timeout=15)
            if r.status_code != 200:
                st.error(f"GitHub API error ({r.status_code}): {r.text[:200]}")
                st.stop()

            failed = [x for x in r.json().get("workflow_runs", []) if x.get("conclusion") == "failure"]
            if not failed:
                st.success("All clear — no failures in the last 10 runs.")
                st.stop()

            latest = failed[0]
            jr = requests.get(f"https://api.github.com/repos/{repo}/actions/runs/{latest['id']}/jobs", headers=headers, timeout=15)
            jobs = []
            if jr.status_code == 200:
                for j in jr.json().get("jobs", []):
                    jobs.append({
                        "job": j["name"],
                        "conclusion": j["conclusion"],
                        "failed_steps": [s["name"] for s in j.get("steps", []) if s.get("conclusion") == "failure"],
                    })

            payload = {
                "severity": severity,
                "workflow": latest["name"],
                "branch": latest["head_branch"],
                "failed_at": latest["created_at"],
                "jobs": jobs,
            }
            client = genai.Client(api_key=gemini_key)
            try:
                resp = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=f"Diagnose this failure:\n{json.dumps(payload, indent=2)}",
                    config=types.GenerateContentConfig(
                        system_instruction=(
                            "Respond strictly with three concise sections:\n"
                            "1. **Where in the pipeline:**\n"
                            "2. **Reason it failed:**\n"
                            "3. **How to fix it:**\n"
                            "No filler."
                        )
                    ),
                )
                st.error(f"**{severity} ALERT** · `{latest['name']}`")
                st.markdown(resp.text)
            except Exception as e:
                st.error(f"Gemini API error: {e}")

# ==============================================================================
# TYPE 2: EVENT / ERROR SIGNAL
# ==============================================================================
elif active["type"] == "Event / Error Signal":
    c1, c2 = st.columns([2, 1])
    with c1:
        stage = st.text_input("Pipeline Stage", value="Bronze -> Silver (dbt / SQL)", key=f"stage_{active['id']}")
    with c2:
        severity = st.selectbox("Alert Level", ["HIGH", "CRITICAL", "MEDIUM"], key=f"sev_{active['id']}")

    error_log = st.text_area(
        "Error Signal",
        placeholder="Paste the error message or alert log here...",
        height=140,
        key=f"err_{active['id']}",
    )

    if st.button("Diagnose", type="primary", key=f"run_{active['id']}"):
        if not gemini_key:
            st.error("Add your Gemini API Key in the sidebar first.")
            st.stop()
        if not error_log.strip():
            st.warning("Paste an error message first.")
            st.stop()

        with st.spinner("Analyzing signal..."):
            client = genai.Client(api_key=gemini_key)
            resp = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=f"Alert: {severity}\nStage: {stage}\nError:\n{error_log}",
                config=types.GenerateContentConfig(
                    system_instruction=(
                        "Respond strictly with three concise sections:\n"
                        "1. **Where in the pipeline:**\n"
                        "2. **Reason it failed:**\n"
                        "3. **How to fix it:**\n"
                        "No filler."
                    )
                ),
            )
            st.error(f"**{severity} ALERT** · `{stage}`")
            st.markdown(resp.text)

# ==============================================================================
# TYPE 3: SNOWFLAKE COST RADAR
# ==============================================================================
elif active["type"] == "Snowflake Cost Radar":
    c1, c2 = st.columns(2)
    with c1:
        unused_days = st.number_input("Unused Threshold (Days)", min_value=7, value=30, step=7, key=f"days_{active['id']}")
        credit_price = st.number_input("Cost per Credit ($)", min_value=0.5, value=3.0, step=0.5, key=f"cred_{active['id']}")
    with c2:
        target_schema = st.text_input("Schema / Database (optional)", placeholder="ANALYTICS.GOLD", key=f"sch_{active['id']}")
        storage_rate = st.number_input("Storage ($ / TB / Month)", min_value=1.0, value=23.0, step=1.0, key=f"stor_{active['id']}")

    if st.button("Analyze Cost Waste", type="primary", key=f"run_{active['id']}"):
        if not gemini_key:
            st.error("Add your Gemini API Key in the sidebar first.")
            st.stop()

        scope = f"`{target_schema}`" if target_schema else "all schemas"
        with st.spinner("Generating cost-cutting plan..."):
            client = genai.Client(api_key=gemini_key)
            resp = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=(
                    f"Snowflake cost audit for {scope}. Unused threshold: {unused_days} days. "
                    f"Credit price: ${credit_price}. Storage: ${storage_rate}/TB/month. "
                    "Provide exact SQL to find the most unused tables with estimated monthly cost and safe cleanup SQL."
                ),
                config=types.GenerateContentConfig(
                    system_instruction=(
                        "Respond strictly with three concise sections:\n"
                        "1. **Where cost is leaking:**\n"
                        "2. **Query to find unused tables & waste:** (ready-to-run Snowflake SQL)\n"
                        "3. **How to cut the cost:** (safe cleanup SQL)\n"
                        "No filler."
                    )
                ),
            )
            st.markdown(resp.text)
