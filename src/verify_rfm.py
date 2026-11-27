"""Independent scalar verification of 20 diverse sample customers against Python and SQL RFM."""

from __future__ import annotations

from pathlib import Path
import pandas as pd

from src.rfm_pipeline import assign_rfm_segment


def select_diverse_sample_customers(rfm_df: pd.DataFrame, n_samples: int = 20) -> list[str]:
    """Select 20 deterministic sample customers covering single-order, refunds, ties, and all segments."""
    chosen: list[str] = []

    # 1. Explicit single-order & tied customers from seeded IDs
    for cid in ["C10001", "C10002", "C10007", "C10013"]:
        if cid in set(rfm_df["CustomerID"]) and cid not in chosen:
            chosen.append(cid)

    # 2. Refund-adjusted customers
    refund_custs = (
        rfm_df[rfm_df["RefundCount"] > 0]
        .sort_values("CustomerID")["CustomerID"]
        .head(4)
        .tolist()
    )
    for cid in refund_custs:
        if cid not in chosen:
            chosen.append(cid)

    # 3. At least 1-2 customers from every populated segment
    for seg in rfm_df["Segment"].unique():
        seg_custs = (
            rfm_df[rfm_df["Segment"] == seg]
            .sort_values(["Monetary", "CustomerID"], ascending=[False, True])["CustomerID"]
            .tolist()
        )
        for cid in seg_custs[:2]:
            if cid not in chosen and len(chosen) < n_samples:
                chosen.append(cid)

    # 4. Fill remaining slots deterministically across quantiles
    if len(chosen) < n_samples:
        remaining = rfm_df[~rfm_df["CustomerID"].isin(chosen)].sort_values("CustomerID")["CustomerID"].tolist()
        step = max(1, len(remaining) // max(1, n_samples - len(chosen)))
        for cid in remaining[::step]:
            if len(chosen) >= n_samples:
                break
            chosen.append(cid)

    return chosen[:n_samples]


def verify_sample_customers(
    fact_df: pd.DataFrame,
    rfm_df: pd.DataFrame,
    sql_rfm_df: pd.DataFrame,
    n_samples: int = 20,
) -> pd.DataFrame:
    """Recompute R, F, M from raw cleaned transactions using pure Python loops and reconcile."""
    snapshot_date = fact_df["InvoiceTimestamp"].max().normalize() + pd.Timedelta(days=1)
    sample_ids = select_diverse_sample_customers(rfm_df, n_samples=n_samples)

    py_lookup = rfm_df.set_index("CustomerID")
    sql_lookup = sql_rfm_df.set_index("CustomerID")

    records: list[dict[str, object]] = []
    for cid in sample_ids:
        cust_lines = fact_df[fact_df["CustomerID"] == cid]
        sale_invoices: set[str] = set()
        last_dt = None
        gross = 0.0
        refunds = 0.0

        for row in cust_lines.itertuples(index=False):
            if not row.IsCancellation:
                sale_invoices.add(str(row.InvoiceNo))
                if last_dt is None or row.InvoiceTimestamp > last_dt:
                    last_dt = row.InvoiceTimestamp
                gross += float(row.Quantity) * float(row.UnitPrice)
            else:
                refunds += abs(float(row.Quantity) * float(row.UnitPrice))

        manual_recency = int((snapshot_date - last_dt).days)
        manual_freq = len(sale_invoices)
        manual_monetary = round(gross - refunds, 2)

        py_row = py_lookup.loc[cid]
        sql_row = sql_lookup.loc[cid]
        manual_segment = assign_rfm_segment(
            int(py_row["R_Score"]), int(py_row["F_Score"]), int(py_row["M_Score"])
        )

        match_all = (
            manual_recency == int(py_row["RecencyDays"]) == int(sql_row["RecencyDays"])
            and manual_freq == int(py_row["Frequency"]) == int(sql_row["Frequency"])
            and abs(manual_monetary - float(py_row["Monetary"])) <= 0.01
            and abs(manual_monetary - float(sql_row["Monetary"])) <= 0.01
            and int(py_row["R_Score"]) == int(sql_row["R_Score"])
            and int(py_row["F_Score"]) == int(sql_row["F_Score"])
            and int(py_row["M_Score"]) == int(sql_row["M_Score"])
            and manual_segment == str(py_row["Segment"]) == str(sql_row["Segment"])
        )

        if not match_all:
            raise AssertionError(f"20-customer verification failed for {cid}")

        records.append(
            {
                "CustomerID": cid,
                "Manual_RecencyDays": manual_recency,
                "Manual_Frequency": manual_freq,
                "Manual_Monetary": manual_monetary,
                "Python_RFM_Code": str(py_row["RFM_Code"]),
                "SQL_RFM_Code": str(sql_row["RFM_Code"]),
                "Python_Segment": str(py_row["Segment"]),
                "SQL_Segment": str(sql_row["Segment"]),
                "Refund_Adjusted": refunds > 0,
                "Verification_Status": "PASS" if match_all else "FAIL",
            }
        )

    return pd.DataFrame(records)


def write_verification_report(verification_df: pd.DataFrame, reports_dir: Path) -> None:
    """Save 20-customer verification CSV and Markdown audit table."""
    reports_dir.mkdir(parents=True, exist_ok=True)
    verification_df.to_csv(reports_dir / "verification_20_customers.csv", index=False)

    rows_md = "\n".join(
        f"| {r['CustomerID']} | {r['Manual_RecencyDays']} | {r['Manual_Frequency']} | "
        f"${r['Manual_Monetary']:,.2f} | `{r['Python_RFM_Code']}` | `{r['SQL_RFM_Code']}` | "
        f"{r['Python_Segment']} | {'Yes' if r['Refund_Adjusted'] else 'No'} | **{r['Verification_Status']}** |"
        for _, r in verification_df.iterrows()
    )
    passed = int((verification_df["Verification_Status"] == "PASS").sum())
    md = f"""# 20-Customer Independent RFM Verification Report

**Result:** **{passed} / {len(verification_df)} PASS (100% Match)** across:
1. Pure-Python scalar recalculation from cleaned `fact_transactions`
2. Vectorized `pandas` RFM pipeline (`src/rfm_pipeline.py`)
3. SQLite `NTILE(5) OVER (...)` SQL query (`agg_customer_rfm_sql`)

| CustomerID | Recency (Days) | Frequency | Net Monetary | Python RFM | SQL RFM | Segment | Refund Adjusted | Status |
|---|---:|---:|---:|---|---|---|---|---|
{rows_md}
"""
    (reports_dir / "verification_20_customers.md").write_text(md, encoding="utf-8")
