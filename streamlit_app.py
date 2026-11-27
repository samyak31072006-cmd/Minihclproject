"""Streamlit Executive Dashboard for Customer Segmentation using RFM.

Designed for zero-friction local execution and Streamlit Community Cloud deployment:
- Uses relative paths only via Path(__file__).resolve().parent
- Automatically builds processed artifacts if missing
- Zero external secrets or database credentials required
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.rfm_pipeline import CANONICAL_SEGMENTS, build_segment_summary, run_full_pipeline


PROJECT_ROOT = Path(__file__).resolve().parent
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
PAYLOAD_PATH = PROCESSED_DIR / "dashboard_payload.json"

SEGMENT_COLORS = {
    "Champions": "#1D4ED8",
    "Loyal Customers": "#0D9488",
    "Potential Loyalists": "#16A34A",
    "Need Attention": "#D97706",
    "At Risk": "#EA580C",
    "Hibernating": "#64748B",
    "Lost": "#DC2626",
}


def apply_dark_theme(fig: go.Figure) -> go.Figure:
    """Apply consistent dark-mode styling to Plotly figures."""
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#E2E8F0"),
    )
    return fig


@st.cache_data(show_spinner="Running RFM analytics pipeline...")
def load_dashboard_data() -> dict:
    if not PAYLOAD_PATH.exists():
        run_full_pipeline()
    return json.loads(PAYLOAD_PATH.read_text(encoding="utf-8"))


def main() -> None:
    st.set_page_config(
        page_title="Customer RFM Segmentation Dashboard",
        page_icon="📊",
        layout="wide",
    )

    payload = load_dashboard_data()
    rfm_df = pd.DataFrame(payload["customers"])
    monthly_df = pd.DataFrame(payload["monthly_segment"])
    verification_df = pd.DataFrame(payload["verification_20"])
    audit = payload["audit"]

    st.title("Customer Segmentation & RFM Analytics Dashboard")
    st.caption(
        f"Snapshot Date: {payload['snapshot_date']} | "
        f"Verified Python & SQL NTILE(5) Parity ({audit['active_rfm_customers']:,} Customers)"
    )

    # Sidebar Slicers
    st.sidebar.header("Dashboard Slicers")
    selected_segments = st.sidebar.multiselect(
        "RFM Segment",
        options=CANONICAL_SEGMENTS,
        default=CANONICAL_SEGMENTS,
    )
    all_countries = sorted(rfm_df["Country"].unique().tolist())
    selected_countries = st.sidebar.multiselect(
        "Country",
        options=all_countries,
        default=all_countries,
    )
    all_channels = sorted(rfm_df["PreferredChannel"].unique().tolist())
    selected_channels = st.sidebar.multiselect(
        "Preferred Channel",
        options=all_channels,
        default=all_channels,
    )
    buyer_filter = st.sidebar.radio(
        "Order Frequency Type",
        options=["All Customers", "Single-Order Only (F=1)", "Repeat Buyers (F>=2)"],
    )

    filtered = rfm_df[
        rfm_df["Segment"].isin(selected_segments)
        & rfm_df["Country"].isin(selected_countries)
        & rfm_df["PreferredChannel"].isin(selected_channels)
    ].copy()

    if buyer_filter == "Single-Order Only (F=1)":
        filtered = filtered[filtered["Frequency"] == 1]
    elif buyer_filter == "Repeat Buyers (F>=2)":
        filtered = filtered[filtered["Frequency"] >= 2]

    summary_df = build_segment_summary(filtered)

    # KPI Row
    k1, k2, k3, k4, k5 = st.columns(5)
    total_cust = len(filtered)
    total_rev = float(filtered["Monetary"].sum()) if total_cust else 0.0
    avg_ltv = float(filtered["Monetary"].mean()) if total_cust else 0.0
    avg_recency = float(filtered["RecencyDays"].mean()) if total_cust else 0.0
    repeat_rate = float((filtered["Frequency"] >= 2).mean() * 100) if total_cust else 0.0

    k1.metric("Active Customers", f"{total_cust:,}")
    k2.metric("Net Revenue", f"${total_rev:,.2f}")
    k3.metric("Avg Customer LTV", f"${avg_ltv:,.2f}")
    k4.metric("Avg Recency (Days)", f"{avg_recency:.1f}")
    k5.metric("Repeat Buyer Rate", f"{repeat_rate:.1f}%")

    tab1, tab2, tab3 = st.tabs(["Segment Overview", "RFM Matrix & Drivers", "Verification & Data Quality"])

    with tab1:
        c1, c2 = st.columns(2)
        with c1:
            fig_share = go.Figure()
            fig_share.add_trace(
                go.Bar(
                    name="Customer Share %",
                    x=summary_df["Segment"],
                    y=summary_df["CustomerSharePct"],
                    marker_color="#2563EB",
                )
            )
            fig_share.add_trace(
                go.Bar(
                    name="Revenue Share %",
                    x=summary_df["Segment"],
                    y=summary_df["RevenueSharePct"],
                    marker_color="#0D9488",
                )
            )
            fig_share.update_layout(
                title="Customer Share % vs Revenue Share % by Segment",
                barmode="group",
                yaxis_title="Percentage (%)",
                margin=dict(t=45, b=20),
            )
            st.plotly_chart(apply_dark_theme(fig_share), use_container_width=True)

        with c2:
            non_empty = summary_df[summary_df["CustomerCount"] > 0]
            if len(non_empty) > 0:
                fig_tree = px.treemap(
                    non_empty,
                    path=["Segment"],
                    values="TotalRevenue",
                    color="Segment",
                    color_discrete_map=SEGMENT_COLORS,
                    hover_data=["CustomerCount", "AvgMonetary", "RevenueSharePct"],
                    title="Net Revenue Contribution by RFM Segment",
                )
                fig_tree.update_layout(margin=dict(t=45, b=10))
                st.plotly_chart(apply_dark_theme(fig_tree), use_container_width=True)
            else:
                st.info("No customers match the current filter selection.")

        m_filtered = monthly_df[monthly_df["Segment"].isin(selected_segments)]
        fig_trend = px.line(
            m_filtered,
            x="YearMonth",
            y="GrossSales",
            color="Segment",
            color_discrete_map=SEGMENT_COLORS,
            markers=True,
            title="Monthly Gross Sales Trend by RFM Segment",
        )
        st.plotly_chart(apply_dark_theme(fig_trend), use_container_width=True)
        st.dataframe(summary_df, use_container_width=True, hide_index=True)

    with tab2:
        c3, c4 = st.columns(2)
        with c3:
            if len(filtered) > 0:
                heatmap_df = (
                    filtered.groupby(["R_Score", "F_Score"], as_index=False)["CustomerID"]
                    .count()
                    .pivot(index="R_Score", columns="F_Score", values="CustomerID")
                    .fillna(0)
                    .reindex(index=[5, 4, 3, 2, 1], columns=[1, 2, 3, 4, 5], fill_value=0)
                )
                fig_heat = px.imshow(
                    heatmap_df,
                    text_auto=True,
                    color_continuous_scale="YlGnBu",
                    title="R-Score vs F-Score Customer Density Matrix",
                    labels=dict(x="Frequency Score (1-5)", y="Recency Score (1-5)", color="Customers"),
                )
                st.plotly_chart(apply_dark_theme(fig_heat), use_container_width=True)

        with c4:
            if len(filtered) > 0:
                fig_scatter = px.scatter(
                    filtered,
                    x="RecencyDays",
                    y="Monetary",
                    size="Frequency",
                    color="Segment",
                    color_discrete_map=SEGMENT_COLORS,
                    hover_data=["CustomerID", "Country", "RFM_Code", "Frequency"],
                    title="Recency vs Net Monetary Spend (Bubble = Frequency)",
                )
                st.plotly_chart(apply_dark_theme(fig_scatter), use_container_width=True)

        st.subheader("Customer Drill-Down Explorer")
        search_id = st.text_input("Search CustomerID (e.g., C10001)")
        table_df = filtered
        if search_id.strip():
            table_df = table_df[table_df["CustomerID"].str.contains(search_id.strip(), case=False)]
        st.dataframe(
            table_df.sort_values("Monetary", ascending=False).head(100),
            use_container_width=True,
            hide_index=True,
        )

    with tab3:
        st.subheader("Data Quality & Financial Reconciliation")
        dq1, dq2, dq3, dq4 = st.columns(4)
        dq1.metric("Raw Rows", f"{audit['raw_rows']:,}")
        dq2.metric("Clean Transactions", f"{audit['clean_transaction_rows']:,}")
        dq3.metric("Gross Sales", f"${audit['gross_sales_amount']:,.2f}")
        dq4.metric("Net RFM Revenue", f"${audit['rfm_net_monetary_total']:,.2f}")

        st.subheader("20-Customer Independent Hand-Check Verification (100% Python == SQL Parity)")
        st.dataframe(verification_df, use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()
