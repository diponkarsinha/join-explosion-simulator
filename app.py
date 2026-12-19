import duckdb
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="Silent Join Explosion Simulator",
    page_icon="💥",
    layout="wide",
)

st.title("Silent Join Explosion Simulator")
st.caption("Pre-flight SQL dry-runner: detect fan-out risk, duplicate keys, and wasted compute before running heavy joins.")

SAMPLE_LEFT = """order_id,customer_id,order_amount
101,C001,120.00
102,C002,85.50
103,C003,210.00
104,C001,45.00
105,C004,300.00
"""

SAMPLE_RIGHT = """customer_id,region,segment
C001,EMEA,Enterprise
C001,NA,Enterprise
C002,EMEA,SMB
C003,APAC,Mid-Market
C003,APAC,Mid-Market
C003,EMEA,Mid-Market
C004,NA,SMB
"""

mode = st.radio(
    "Choose Mode",
    ["Mode A: Key Profile Simulator (No Data Upload)", "Mode B: Sample CSV Dry-Run (DuckDB)"],
    horizontal=True,
)

if mode.startswith("Mode A"):
    col_l, col_r = st.columns(2)
    with col_l:
        st.subheader("Left Table Profile")
        left_rows = st.number_input("Total Rows (Left)", min_value=1, value=1_000_000, step=100_000)
        left_distinct = st.number_input("Distinct Join Keys (Left)", min_value=1, value=950_000, step=50_000)
        left_nulls_pct = st.slider("NULL Key % (Left)", 0.0, 50.0, 1.0, 0.5)
    with col_r:
        st.subheader("Right Table Profile")
        right_rows = st.number_input("Total Rows (Right)", min_value=1, value=500_000, step=50_000)
        right_distinct = st.number_input("Distinct Join Keys (Right)", min_value=1, value=250_000, step=50_000)
        right_nulls_pct = st.slider("NULL Key % (Right)", 0.0, 50.0, 0.5, 0.5)

    join_type = st.selectbox("Join Type", ["LEFT JOIN", "INNER JOIN", "FULL OUTER JOIN"])
    cost_per_million = st.number_input("Est. Warehouse Cost per 1M Output Rows ($)", min_value=0.01, value=0.50, step=0.10)

    if st.button("Run Pre-Flight Estimate", type="primary"):
        l_non_null = left_rows * (1 - left_nulls_pct / 100)
        r_non_null = right_rows * (1 - right_nulls_pct / 100)
        r_avg_dup = max(1.0, r_non_null / right_distinct)

        matched_rows = l_non_null * r_avg_dup
        if join_type == "LEFT JOIN":
            est_output = int(matched_rows + (left_rows * left_nulls_pct / 100))
        elif join_type == "INNER JOIN":
            est_output = int(matched_rows)
        else:
            est_output = int(matched_rows + (left_rows * left_nulls_pct / 100) + (right_rows * right_nulls_pct / 100))

        multiplier = est_output / left_rows
        est_cost = (est_output / 1_000_000) * cost_per_million

        if multiplier <= 1.05:
            st.success("**SAFE (1:1 or N:1)** — No significant fan-out detected.")
        elif multiplier <= 2.0:
            st.warning(f"**WARNING (Moderate Fan-Out)** — Output is **{multiplier:.2f}x** larger than the left table.")
        else:
            st.error(f"**CRITICAL (Silent Join Explosion)** — Output explodes to **{multiplier:.2f}x** the left table!")

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Left Table Rows", f"{left_rows:,}")
        m2.metric("Est. Output Rows", f"{est_output:,}", f"{multiplier:.2f}x")
        m3.metric("Right Key Avg Multiplicity", f"{r_avg_dup:.2f}x")
        m4.metric("Est. Compute Cost", f"${est_cost:,.2f}")

        chart_df = pd.DataFrame(
            {"Rows": [left_rows, est_output]},
            index=["Left Input Rows", "Estimated Join Output"],
        )
        st.bar_chart(chart_df)

        if r_avg_dup > 1.05:
            st.subheader("Recommended SQL Fix (Deduplicate Right Table Before Joining)")
            st.code(
                """WITH right_dedup AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY join_key ORDER BY updated_at DESC) AS rn
    FROM right_table
    WHERE join_key IS NOT NULL
)
SELECT l.*, r.*
FROM left_table l
LEFT JOIN right_dedup r
  ON l.join_key = r.join_key
 AND r.rn = 1;""",
                language="sql",
            )
else:
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Left CSV (e.g., orders)")
        left_file = st.file_uploader("Upload Left CSV", type=["csv"], key="left")
        left_text = left_file.getvalue().decode("utf-8") if left_file else st.text_area("Or edit sample Left CSV", SAMPLE_LEFT, height=160)
    with col2:
        st.subheader("Right CSV (e.g., customers)")
        right_file = st.file_uploader("Upload Right CSV", type=["csv"], key="right")
        right_text = right_file.getvalue().decode("utf-8") if right_file else st.text_area("Or edit sample Right CSV", SAMPLE_RIGHT, height=160)

    join_key = st.text_input("Join Key Column Name", value="customer_id")
    join_type_b = st.selectbox("Join Type", ["LEFT JOIN", "INNER JOIN"], key="jt_b")

    if st.button("Simulate Join with DuckDB", type="primary"):
        try:
            con = duckdb.connect()
            left_df = pd.read_csv(pd.io.common.StringIO(left_text))
            right_df = pd.read_csv(pd.io.common.StringIO(right_text))

            con.register("left_tbl", left_df)
            con.register("right_tbl", right_df)

            out_df = con.execute(f"""
                SELECT l.*, r.*
                FROM left_tbl l
                {join_type_b} right_tbl r
                  ON l.{join_key} = r.{join_key}
            """).df()

            dup_keys_df = con.execute(f"""
                SELECT {join_key}, COUNT(*) AS duplicate_count
                FROM right_tbl
                GROUP BY {join_key}
                HAVING COUNT(*) > 1
                ORDER BY duplicate_count DESC
                LIMIT 10
            """).df()

            ratio = len(out_df) / max(1, len(left_df))
            m1, m2, m3 = st.columns(3)
            m1.metric("Left Rows", len(left_df))
            m2.metric("Joined Output Rows", len(out_df), f"{ratio:.2f}x")
            m3.metric("Offending Duplicate Keys (Right)", len(dup_keys_df))

            if ratio > 1.0:
                st.error(f"Join exploded by **{ratio:.2f}x** because the right table has duplicate `{join_key}` values.")
            else:
                st.success("Safe join! Output row count did not exceed the left table.")

            if not dup_keys_df.empty:
                st.subheader("Top Offending Duplicate Keys in Right Table")
                st.dataframe(dup_keys_df, use_container_width=True, hide_index=True)

            st.subheader("Preview of Joined Output")
            st.dataframe(out_df.head(50), use_container_width=True, hide_index=True)
        except Exception as e:
            st.error(f"Error running simulation: {e}")
