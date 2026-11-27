"""End-to-end data cleaning, star-schema export, SQLite NTILE parity, and Python RFM scoring."""

from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime
import json
from pathlib import Path
import sqlite3
from typing import Any

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DATA_PATH = PROJECT_ROOT / "data" / "raw" / "online_retail_transactions.csv"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
REPORTS_DIR = PROJECT_ROOT / "reports"
SQLITE_DB_PATH = PROCESSED_DIR / "rfm_analytics.db"

CANONICAL_SEGMENTS = [
    "Champions",
    "Loyal Customers",
    "Potential Loyalists",
    "Need Attention",
    "At Risk",
    "Hibernating",
    "Lost",
]

SEGMENT_DESCRIPTIONS = {
    "Champions": "Recent, frequent, high-spend buyers; top loyalty and advocacy candidates.",
    "Loyal Customers": "Consistent repeat buyers with solid spend; ideal for upsell and VIP tiers.",
    "Potential Loyalists": "Recent buyers with 1-3 orders; prime target for second-order nurture.",
    "Need Attention": "Mid-recency customers showing early cooling; respond well to timely promos.",
    "At Risk": "Previously active/high-value customers who have not purchased recently.",
    "Hibernating": "Low recency, low frequency, low spend; candidates for low-cost win-back.",
    "Lost": "Stalest recency and lowest engagement; suppress high-cost acquisition spend.",
}

COUNTRY_ALIASES = {
    "uk": "United Kingdom",
    "u.k.": "United Kingdom",
    "united kingdom": "United Kingdom",
    "usa": "United States",
    "us": "United States",
    "u.s.a.": "United States",
    "united states": "United States",
    "germany": "Germany",
    "france": "France",
    "canada": "Canada",
    "australia": "Australia",
    "netherlands": "Netherlands",
}


@dataclass
class DataQualityAudit:
    raw_rows: int
    exact_duplicates_removed: int
    missing_customer_id_rows: int
    non_positive_unit_price_rows: int
    invalid_date_rows: int
    zero_quantity_rows: int
    country_values_standardized: int
    mixed_date_formats_parsed: int
    clean_transaction_rows: int
    cancellation_lines_count: int
    positive_sale_lines_count: int
    refund_only_customers_quarantined: int
    gross_sales_amount: float
    refund_amount: float
    net_sales_amount: float
    active_rfm_customers: int
    rfm_net_monetary_total: float


def standardize_country(value: Any) -> tuple[str, bool]:
    """Normalize country strings and return (cleaned_country, was_modified)."""
    raw = "" if pd.isna(value) else str(value)
    stripped = raw.strip()
    key = stripped.lower()
    normalized = COUNTRY_ALIASES.get(key, stripped.title())
    return normalized, normalized != raw


def parse_mixed_datetime(series: pd.Series) -> tuple[pd.Series, int]:
    """Parse ISO and day-first timestamps, returning parsed series and non-ISO count."""
    raw_str = series.astype(str).str.strip()
    iso_parsed = pd.to_datetime(raw_str, format="%Y-%m-%d %H:%M:%S", errors="coerce")
    needs_fallback = iso_parsed.isna()
    fallback_count = int(needs_fallback.sum())
    if fallback_count > 0:
        fallback_parsed = pd.to_datetime(
            raw_str[needs_fallback],
            format="%d/%m/%Y %H:%M",
            errors="coerce",
        )
        still_na = fallback_parsed.isna()
        if still_na.any():
            generic = pd.to_datetime(
                raw_str[needs_fallback][still_na],
                errors="coerce",
                dayfirst=True,
            )
            fallback_parsed.loc[still_na] = generic
        iso_parsed.loc[needs_fallback] = fallback_parsed
    return iso_parsed, fallback_count


def assign_rfm_segment(r: int, f: int, m: int) -> str:
    """Assign one of 7 mutually exclusive, collectively exhaustive RFM segments."""
    if r >= 4 and f >= 4 and m >= 4:
        return "Champions"
    if r >= 3 and f >= 3 and m >= 3:
        return "Loyal Customers"
    if r >= 4:
        return "Potential Loyalists"
    if r == 3:
        return "Need Attention"
    if r <= 2 and (f >= 3 or m >= 3):
        return "At Risk"
    if r == 2:
        return "Hibernating"
    return "Lost"


def sql_ntile_buckets(n_rows: int, n_buckets: int = 5) -> np.ndarray:
    """Return 1-indexed NTILE(k) bucket array matching SQL standard NTILE behavior."""
    if n_rows == 0:
        return np.array([], dtype=int)
    q, rem = divmod(n_rows, n_buckets)
    buckets: list[int] = []
    for bucket in range(1, n_buckets + 1):
        size = q + (1 if bucket <= rem else 0)
        if size > 0:
            buckets.extend([bucket] * size)
    return np.array(buckets, dtype=int)


def compute_rfm_python(
    fact_df: pd.DataFrame,
    snapshot_date: pd.Timestamp | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute customer RFM metrics, NTILE(5) scores, and segments from cleaned transactions.

    Returns (rfm_df, quarantined_non_positive_customers_df).
    """
    if snapshot_date is None:
        snapshot_date = fact_df["InvoiceTimestamp"].max().normalize() + pd.Timedelta(days=1)

    sales_only = fact_df[~fact_df["IsCancellation"]].copy()
    refunds_only = fact_df[fact_df["IsCancellation"]].copy()

    gross_agg = (
        sales_only.groupby("CustomerID", as_index=False)
        .agg(
            LastPurchaseDate=("InvoiceTimestamp", "max"),
            FirstPurchaseDate=("InvoiceTimestamp", "min"),
            Frequency=("InvoiceNo", "nunique"),
            TotalItemsPurchased=("Quantity", "sum"),
            GrossSpend=("LineTotal", "sum"),
            Country=("Country", lambda s: s.mode().iloc[0]),
            PreferredChannel=("Channel", lambda s: s.mode().iloc[0]),
        )
    )

    refund_agg = (
        refunds_only.groupby("CustomerID", as_index=False)
        .agg(
            RefundCount=("InvoiceNo", "nunique"),
            RefundAmount=("LineTotal", lambda s: abs(float(s.sum()))),
        )
    )

    merged = gross_agg.merge(refund_agg, on="CustomerID", how="left")
    merged["RefundCount"] = merged["RefundCount"].fillna(0).astype(int)
    merged["RefundAmount"] = merged["RefundAmount"].fillna(0.0).round(2)
    merged["GrossSpend"] = merged["GrossSpend"].round(2)
    merged["Monetary"] = (merged["GrossSpend"] - merged["RefundAmount"]).round(2)
    merged["RecencyDays"] = (snapshot_date - merged["LastPurchaseDate"]).dt.days.astype(int)
    merged["TenureDays"] = (
        merged["LastPurchaseDate"] - merged["FirstPurchaseDate"]
    ).dt.days.astype(int)
    merged["AvgOrderValue"] = (merged["Monetary"] / merged["Frequency"]).round(2)

    quarantined = merged[merged["Monetary"] <= 0].copy().reset_index(drop=True)
    rfm = merged[merged["Monetary"] > 0].copy().reset_index(drop=True)

    # Exact SQL NTILE(5) parity using deterministic tie-breaking on CustomerID ASC
    n = len(rfm)
    rfm = rfm.sort_values(["RecencyDays", "CustomerID"], ascending=[False, True]).reset_index(drop=True)
    rfm["R_Score"] = sql_ntile_buckets(n, 5)

    rfm = rfm.sort_values(["Frequency", "CustomerID"], ascending=[True, True]).reset_index(drop=True)
    rfm["F_Score"] = sql_ntile_buckets(n, 5)

    rfm = rfm.sort_values(["Monetary", "CustomerID"], ascending=[True, True]).reset_index(drop=True)
    rfm["M_Score"] = sql_ntile_buckets(n, 5)

    rfm["RFM_Code"] = (
        rfm["R_Score"].astype(str) + rfm["F_Score"].astype(str) + rfm["M_Score"].astype(str)
    )
    rfm["RFM_Total"] = rfm["R_Score"] + rfm["F_Score"] + rfm["M_Score"]
    rfm["Segment"] = [
        assign_rfm_segment(int(r), int(f), int(m))
        for r, f, m in zip(rfm["R_Score"], rfm["F_Score"], rfm["M_Score"])
    ]
    rfm = rfm.sort_values(["Monetary", "CustomerID"], ascending=[False, True]).reset_index(drop=True)
    return rfm, quarantined


def build_segment_summary(rfm_df: pd.DataFrame) -> pd.DataFrame:
    """Summarize each canonical RFM segment, gracefully preserving empty segments as 0."""
    total_customers = max(len(rfm_df), 1)
    total_revenue = float(rfm_df["Monetary"].sum()) if len(rfm_df) > 0 else 0.0

    grouped = (
        rfm_df.groupby("Segment", as_index=False)
        .agg(
            CustomerCount=("CustomerID", "count"),
            TotalRevenue=("Monetary", "sum"),
            AvgMonetary=("Monetary", "mean"),
            MedianMonetary=("Monetary", "median"),
            AvgFrequency=("Frequency", "mean"),
            AvgRecencyDays=("RecencyDays", "mean"),
            AvgOrderValue=("AvgOrderValue", "mean"),
            SingleOrderCustomers=("Frequency", lambda s: int((s == 1).sum())),
        )
    )

    canonical_df = pd.DataFrame({"Segment": CANONICAL_SEGMENTS})
    summary = canonical_df.merge(grouped, on="Segment", how="left")
    fill_zero_cols = [
        "CustomerCount",
        "TotalRevenue",
        "AvgMonetary",
        "MedianMonetary",
        "AvgFrequency",
        "AvgRecencyDays",
        "AvgOrderValue",
        "SingleOrderCustomers",
    ]
    for col in fill_zero_cols:
        summary[col] = summary[col].fillna(0)

    summary["CustomerCount"] = summary["CustomerCount"].astype(int)
    summary["SingleOrderCustomers"] = summary["SingleOrderCustomers"].astype(int)
    summary["TotalRevenue"] = summary["TotalRevenue"].round(2)
    summary["AvgMonetary"] = summary["AvgMonetary"].round(2)
    summary["MedianMonetary"] = summary["MedianMonetary"].round(2)
    summary["AvgFrequency"] = summary["AvgFrequency"].round(2)
    summary["AvgRecencyDays"] = summary["AvgRecencyDays"].round(1)
    summary["AvgOrderValue"] = summary["AvgOrderValue"].round(2)
    summary["CustomerSharePct"] = (summary["CustomerCount"] / total_customers * 100).round(2)
    summary["RevenueSharePct"] = (
        (summary["TotalRevenue"] / total_revenue * 100).round(2)
        if total_revenue > 0
        else 0.0
    )
    summary["RecommendedAction"] = summary["Segment"].map(SEGMENT_DESCRIPTIONS)
    return summary


def clean_transactions(raw_df: pd.DataFrame) -> tuple[pd.DataFrame, DataQualityAudit, pd.DataFrame]:
    """Clean raw transactions and return (cleaned_fact_df, audit, quarantined_rows_df)."""
    df = raw_df.copy()
    raw_rows = len(df)
    quarantined_parts: list[pd.DataFrame] = []

    # 1. Exact duplicate removal
    dup_mask = df.duplicated(keep="first")
    exact_duplicates_removed = int(dup_mask.sum())
    if exact_duplicates_removed > 0:
        q = df[dup_mask].copy()
        q["QuarantineReason"] = "Exact duplicate row"
        quarantined_parts.append(q)
    df = df[~dup_mask].copy()

    # 2. Missing CustomerID
    df["CustomerID"] = df["CustomerID"].fillna("").astype(str).str.strip()
    missing_cid_mask = df["CustomerID"].isin(["", "nan", "None", "NULL"])
    missing_customer_id_rows = int(missing_cid_mask.sum())
    if missing_customer_id_rows > 0:
        q = df[missing_cid_mask].copy()
        q["QuarantineReason"] = "Missing CustomerID"
        quarantined_parts.append(q)
    df = df[~missing_cid_mask].copy()

    # 3. Non-positive UnitPrice
    df["UnitPrice"] = pd.to_numeric(df["UnitPrice"], errors="coerce")
    bad_price_mask = df["UnitPrice"].isna() | (df["UnitPrice"] <= 0)
    non_positive_unit_price_rows = int(bad_price_mask.sum())
    if non_positive_unit_price_rows > 0:
        q = df[bad_price_mask].copy()
        q["QuarantineReason"] = "Non-positive or invalid UnitPrice"
        quarantined_parts.append(q)
    df = df[~bad_price_mask].copy()

    # 4. Zero Quantity
    df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce")
    bad_qty_mask = df["Quantity"].isna() | (df["Quantity"] == 0)
    zero_quantity_rows = int(bad_qty_mask.sum())
    if zero_quantity_rows > 0:
        q = df[bad_qty_mask].copy()
        q["QuarantineReason"] = "Zero or invalid Quantity"
        quarantined_parts.append(q)
    df = df[~bad_qty_mask].copy()
    df["Quantity"] = df["Quantity"].astype(int)

    # 5. Date parsing (mixed ISO and DD/MM/YYYY)
    parsed_dates, mixed_date_formats_parsed = parse_mixed_datetime(df["InvoiceDate"])
    bad_date_mask = parsed_dates.isna()
    invalid_date_rows = int(bad_date_mask.sum())
    if invalid_date_rows > 0:
        q = df[bad_date_mask].copy()
        q["QuarantineReason"] = "Unparseable InvoiceDate"
        quarantined_parts.append(q)
    df = df[~bad_date_mask].copy()
    df["InvoiceTimestamp"] = parsed_dates[~bad_date_mask]
    df["InvoiceDateOnly"] = df["InvoiceTimestamp"].dt.strftime("%Y-%m-%d")
    df["DateKey"] = df["InvoiceTimestamp"].dt.strftime("%Y%m%d").astype(int)

    # 6. Country standardization
    standardized_pairs = df["Country"].apply(standardize_country)
    df["Country"] = [p[0] for p in standardized_pairs]
    country_values_standardized = sum(1 for p in standardized_pairs if p[1])

    # 7. Derived line metrics
    df["InvoiceNo"] = df["InvoiceNo"].astype(str).str.strip()
    df["StockCode"] = df["StockCode"].astype(str).str.strip()
    df["Description"] = df["Description"].astype(str).str.strip()
    df["Category"] = df["Category"].astype(str).str.strip()
    df["Channel"] = df["Channel"].astype(str).str.strip()
    df["IsCancellation"] = df["InvoiceNo"].str.startswith("C") | (df["Quantity"] < 0)
    df["LineTotal"] = (df["Quantity"] * df["UnitPrice"]).round(2)

    quarantined_rows_df = (
        pd.concat(quarantined_parts, ignore_index=True)
        if quarantined_parts
        else pd.DataFrame(columns=list(raw_df.columns) + ["QuarantineReason"])
    )

    gross_sales = float(df.loc[~df["IsCancellation"], "LineTotal"].sum())
    refund_amt = float(abs(df.loc[df["IsCancellation"], "LineTotal"].sum()))
    net_sales = float(df["LineTotal"].sum())

    audit = DataQualityAudit(
        raw_rows=raw_rows,
        exact_duplicates_removed=exact_duplicates_removed,
        missing_customer_id_rows=missing_customer_id_rows,
        non_positive_unit_price_rows=non_positive_unit_price_rows,
        invalid_date_rows=invalid_date_rows,
        zero_quantity_rows=zero_quantity_rows,
        country_values_standardized=country_values_standardized,
        mixed_date_formats_parsed=mixed_date_formats_parsed,
        clean_transaction_rows=len(df),
        cancellation_lines_count=int(df["IsCancellation"].sum()),
        positive_sale_lines_count=int((~df["IsCancellation"]).sum()),
        refund_only_customers_quarantined=0,
        gross_sales_amount=round(gross_sales, 2),
        refund_amount=round(refund_amt, 2),
        net_sales_amount=round(net_sales, 2),
        active_rfm_customers=0,
        rfm_net_monetary_total=0.0,
    )
    return df.reset_index(drop=True), audit, quarantined_rows_df


def export_star_schema_and_sqlite(
    fact_df: pd.DataFrame,
    rfm_df: pd.DataFrame,
    processed_dir: Path = PROCESSED_DIR,
    sqlite_path: Path = SQLITE_DB_PATH,
) -> pd.DataFrame:
    """Persist Star Schema CSVs + SQLite database and return SQLite NTILE(5) RFM result."""
    processed_dir.mkdir(parents=True, exist_ok=True)

    dim_customer = (
        rfm_df[
            [
                "CustomerID",
                "Country",
                "PreferredChannel",
                "FirstPurchaseDate",
                "LastPurchaseDate",
                "Segment",
            ]
        ]
        .copy()
    )
    dim_customer["FirstPurchaseDate"] = dim_customer["FirstPurchaseDate"].dt.strftime("%Y-%m-%d")
    dim_customer["LastPurchaseDate"] = dim_customer["LastPurchaseDate"].dt.strftime("%Y-%m-%d")

    dim_product = (
        fact_df[["StockCode", "Description", "Category"]]
        .drop_duplicates(subset=["StockCode"])
        .sort_values("StockCode")
        .reset_index(drop=True)
    )

    unique_dates = pd.Series(sorted(fact_df["InvoiceTimestamp"].dt.normalize().unique()))
    dim_date = pd.DataFrame(
        {
            "DateKey": unique_dates.dt.strftime("%Y%m%d").astype(int),
            "FullDate": unique_dates.dt.strftime("%Y-%m-%d"),
            "Year": unique_dates.dt.year,
            "Quarter": unique_dates.dt.quarter,
            "MonthNumber": unique_dates.dt.month,
            "MonthName": unique_dates.dt.strftime("%b"),
            "YearMonth": unique_dates.dt.strftime("%Y-%m"),
            "DayOfWeek": unique_dates.dt.strftime("%A"),
            "IsWeekend": unique_dates.dt.dayofweek.isin([5, 6]).astype(int),
        }
    )

    fact_export = fact_df[
        [
            "InvoiceNo",
            "CustomerID",
            "StockCode",
            "DateKey",
            "InvoiceTimestamp",
            "Quantity",
            "UnitPrice",
            "LineTotal",
            "IsCancellation",
            "Country",
            "Channel",
        ]
    ].copy()
    fact_export["InvoiceTimestampStr"] = fact_export["InvoiceTimestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")
    fact_export["IsCancellationInt"] = fact_export["IsCancellation"].astype(int)
    fact_export = fact_export.drop(columns=["InvoiceTimestamp", "IsCancellation"]).rename(
        columns={"InvoiceTimestampStr": "InvoiceTimestamp", "IsCancellationInt": "IsCancellation"}
    )

    rfm_export = rfm_df.copy()
    rfm_export["FirstPurchaseDate"] = rfm_export["FirstPurchaseDate"].dt.strftime("%Y-%m-%d %H:%M:%S")
    rfm_export["LastPurchaseDate"] = rfm_export["LastPurchaseDate"].dt.strftime("%Y-%m-%d %H:%M:%S")

    dim_customer.to_csv(processed_dir / "dim_customer.csv", index=False)
    dim_product.to_csv(processed_dir / "dim_product.csv", index=False)
    dim_date.to_csv(processed_dir / "dim_date.csv", index=False)
    fact_export.to_csv(processed_dir / "fact_transactions.csv", index=False)
    rfm_export.to_csv(processed_dir / "rfm_customer_segments.csv", index=False)

    if sqlite_path.exists():
        sqlite_path.unlink()

    snapshot_date = (fact_df["InvoiceTimestamp"].max().normalize() + pd.Timedelta(days=1)).strftime(
        "%Y-%m-%d %H:%M:%S"
    )
    with sqlite3.connect(sqlite_path) as conn:
        dim_customer.to_sql("dim_customer", conn, index=False, if_exists="replace")
        dim_product.to_sql("dim_product", conn, index=False, if_exists="replace")
        dim_date.to_sql("dim_date", conn, index=False, if_exists="replace")
        fact_export.to_sql("fact_transactions", conn, index=False, if_exists="replace")
        rfm_export.to_sql("agg_customer_rfm_python", conn, index=False, if_exists="replace")

        sql_ntile_query = f"""
        WITH customer_base AS (
            SELECT
                CustomerID,
                MAX(CASE WHEN IsCancellation = 0 THEN InvoiceTimestamp END) AS LastPurchaseDate,
                COUNT(DISTINCT CASE WHEN IsCancellation = 0 THEN InvoiceNo END) AS Frequency,
                ROUND(SUM(LineTotal), 2) AS Monetary
            FROM fact_transactions
            GROUP BY CustomerID
            HAVING SUM(LineTotal) > 0
               AND COUNT(DISTINCT CASE WHEN IsCancellation = 0 THEN InvoiceNo END) > 0
        ),
        rfm_metrics AS (
            SELECT
                CustomerID,
                CAST(julianday('{snapshot_date}') - julianday(LastPurchaseDate) AS INTEGER) AS RecencyDays,
                Frequency,
                Monetary
            FROM customer_base
        ),
        rfm_scored AS (
            SELECT
                CustomerID,
                RecencyDays,
                Frequency,
                Monetary,
                NTILE(5) OVER (ORDER BY RecencyDays DESC, CustomerID ASC) AS R_Score,
                NTILE(5) OVER (ORDER BY Frequency ASC, CustomerID ASC) AS F_Score,
                NTILE(5) OVER (ORDER BY Monetary ASC, CustomerID ASC) AS M_Score
            FROM rfm_metrics
        )
        SELECT
            CustomerID,
            RecencyDays,
            Frequency,
            Monetary,
            R_Score,
            F_Score,
            M_Score,
            CAST(R_Score AS TEXT) || CAST(F_Score AS TEXT) || CAST(M_Score AS TEXT) AS RFM_Code,
            CASE
                WHEN R_Score >= 4 AND F_Score >= 4 AND M_Score >= 4 THEN 'Champions'
                WHEN R_Score >= 3 AND F_Score >= 3 AND M_Score >= 3 THEN 'Loyal Customers'
                WHEN R_Score >= 4 THEN 'Potential Loyalists'
                WHEN R_Score = 3 THEN 'Need Attention'
                WHEN R_Score <= 2 AND (F_Score >= 3 OR M_Score >= 3) THEN 'At Risk'
                WHEN R_Score = 2 THEN 'Hibernating'
                ELSE 'Lost'
            END AS Segment
        FROM rfm_scored
        ORDER BY Monetary DESC, CustomerID ASC;
        """
        sql_rfm_df = pd.read_sql_query(sql_ntile_query, conn)
        sql_rfm_df.to_sql("agg_customer_rfm_sql", conn, index=False, if_exists="replace")

    return sql_rfm_df


def build_dashboard_payload(
    fact_df: pd.DataFrame,
    rfm_df: pd.DataFrame,
    segment_summary_df: pd.DataFrame,
    audit: DataQualityAudit,
    verification_df: pd.DataFrame,
) -> dict[str, Any]:
    """Create compact JSON payload powering both static HTML dashboard and Streamlit app."""
    sales_df = fact_df[~fact_df["IsCancellation"]].copy()
    sales_df["YearMonth"] = sales_df["InvoiceTimestamp"].dt.strftime("%Y-%m")

    cust_seg_map = rfm_df.set_index("CustomerID")["Segment"].to_dict()
    sales_df["Segment"] = sales_df["CustomerID"].map(cust_seg_map).fillna("Other")

    monthly_segment = (
        sales_df.groupby(["YearMonth", "Segment"], as_index=False)
        .agg(
            GrossSales=("LineTotal", "sum"),
            Orders=("InvoiceNo", "nunique"),
            ActiveCustomers=("CustomerID", "nunique"),
        )
        .sort_values(["YearMonth", "Segment"])
    )
    monthly_segment["GrossSales"] = monthly_segment["GrossSales"].round(2)

    country_segment = (
        rfm_df.groupby(["Country", "Segment"], as_index=False)
        .agg(Customers=("CustomerID", "count"), Revenue=("Monetary", "sum"))
        .sort_values(["Country", "Segment"])
    )
    country_segment["Revenue"] = country_segment["Revenue"].round(2)

    category_perf = (
        sales_df.groupby("Category", as_index=False)
        .agg(Revenue=("LineTotal", "sum"), UnitsSold=("Quantity", "sum"), Orders=("InvoiceNo", "nunique"))
        .sort_values("Revenue", ascending=False)
    )
    category_perf["Revenue"] = category_perf["Revenue"].round(2)

    # Compact per-customer table for interactive dashboard filtering
    customer_records = rfm_df[
        [
            "CustomerID",
            "Country",
            "PreferredChannel",
            "RecencyDays",
            "Frequency",
            "Monetary",
            "AvgOrderValue",
            "R_Score",
            "F_Score",
            "M_Score",
            "RFM_Code",
            "Segment",
        ]
    ].copy()

    return {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "snapshot_date": (fact_df["InvoiceTimestamp"].max().normalize() + pd.Timedelta(days=1)).strftime(
            "%Y-%m-%d"
        ),
        "audit": asdict(audit),
        "segment_summary": segment_summary_df.to_dict(orient="records"),
        "monthly_segment": monthly_segment.to_dict(orient="records"),
        "country_segment": country_segment.to_dict(orient="records"),
        "category_performance": category_perf.to_dict(orient="records"),
        "customers": customer_records.to_dict(orient="records"),
        "verification_20": verification_df.to_dict(orient="records"),
    }


def write_data_quality_and_insights_reports(
    fact_df: pd.DataFrame,
    rfm_df: pd.DataFrame,
    segment_summary_df: pd.DataFrame,
    quarantined_rows_df: pd.DataFrame,
    quarantined_refund_custs: pd.DataFrame,
    audit: DataQualityAudit,
    reports_dir: Path = REPORTS_DIR,
) -> None:
    """Write Markdown data quality report and business insights summary."""
    reports_dir.mkdir(parents=True, exist_ok=True)
    quarantined_rows_df.to_csv(reports_dir / "quarantined_raw_rows.csv", index=False)
    quarantined_refund_custs.to_csv(reports_dir / "quarantined_refund_customers.csv", index=False)

    dq_md = f"""# Data Quality & Reconciliation Report

## 1. Raw-to-Clean Row Funnel

| Stage | Row Count | Notes |
|---|---:|---|
| Raw input rows (`online_retail_transactions.csv`) | {audit.raw_rows:,} | Includes intentional dirty test cases |
| Exact duplicates removed | -{audit.exact_duplicates_removed:,} | Deduplicated across all raw columns |
| Missing `CustomerID` rows quarantined | -{audit.missing_customer_id_rows:,} | Guest checkouts cannot be tracked in customer RFM |
| Non-positive `UnitPrice` rows quarantined | -{audit.non_positive_unit_price_rows:,} | Zero or negative prices removed |
| Zero `Quantity` rows quarantined | -{audit.zero_quantity_rows:,} | Non-transactional lines |
| Invalid `InvoiceDate` rows quarantined | -{audit.invalid_date_rows:,} | Unparseable timestamps |
| **Clean transaction rows (`fact_transactions`)** | **{audit.clean_transaction_rows:,}** | **100% valid customer transactions** |

## 2. Standardization & Edge-Case Handling

- **Country Standardization:** Normalized **{audit.country_values_standardized:,}** country values (whitespace trimming and alias mapping such as `USA` -> `United States`, `united kingdom` -> `United Kingdom`).
- **Mixed Date Formats:** Parsed **{audit.mixed_date_formats_parsed:,}** `DD/MM/YYYY HH:MM` timestamps alongside standard ISO `YYYY-MM-DD HH:MM:SS` records.
- **Refund / Cancellation Lines:** Retained **{audit.cancellation_lines_count:,}** cancellation lines (`InvoiceNo` starting with `C`, negative `Quantity`) to compute **Net Monetary Spend = Gross Sales - Refunds** accurately.
- **Full-Refund Customers Quarantined:** **{audit.refund_only_customers_quarantined}** customers (`{", ".join(quarantined_refund_custs["CustomerID"].tolist())}`) had 100% refunded spend (`Net Monetary <= 0`) and were separated into `reports/quarantined_refund_customers.csv`.

## 3. Financial Reconciliation

| Metric | Amount (USD) |
|---|---:|
| Gross Positive Sales (`{audit.positive_sale_lines_count:,}` lines) | ${audit.gross_sales_amount:,.2f} |
| Total Refunds / Cancellations (`{audit.cancellation_lines_count:,}` lines) | -${audit.refund_amount:,.2f} |
| Net Sales in `fact_transactions` | ${audit.net_sales_amount:,.2f} |
| Active RFM Cohort Net Monetary (`{audit.active_rfm_customers:,}` customers) | ${audit.rfm_net_monetary_total:,.2f} |
| Reconciliation Difference | ${abs(audit.net_sales_amount - audit.rfm_net_monetary_total):,.2f} |
"""
    (reports_dir / "DATA_QUALITY_REPORT.md").write_text(dq_md, encoding="utf-8")

    # Compute Pareto & segment metrics for Insights Summary
    sorted_rfm = rfm_df.sort_values("Monetary", ascending=False).reset_index(drop=True)
    top_20_n = max(1, int(round(0.20 * len(sorted_rfm))))
    top_20_rev = float(sorted_rfm.iloc[:top_20_n]["Monetary"].sum())
    total_rev = float(sorted_rfm["Monetary"].sum())
    top_20_share = (top_20_rev / total_rev * 100) if total_rev > 0 else 0.0

    champions_row = segment_summary_df[segment_summary_df["Segment"] == "Champions"].iloc[0]
    at_risk_row = segment_summary_df[segment_summary_df["Segment"] == "At Risk"].iloc[0]
    pot_row = segment_summary_df[segment_summary_df["Segment"] == "Potential Loyalists"].iloc[0]
    single_order_total = int((rfm_df["Frequency"] == 1).sum())
    single_order_pct = single_order_total / len(rfm_df) * 100

    top_countries = (
        rfm_df.groupby("Country", as_index=False)
        .agg(Customers=("CustomerID", "count"), Revenue=("Monetary", "sum"))
        .sort_values("Revenue", ascending=False)
        .head(3)
    )
    country_lines = "\n".join(
        f"- **{row['Country']}**: {int(row['Customers']):,} customers | ${row['Revenue']:,.2f} net revenue"
        for _, row in top_countries.iterrows()
    )

    seg_table_rows = "\n".join(
        f"| {r['Segment']} | {int(r['CustomerCount']):,} | {r['CustomerSharePct']:.1f}% | "
        f"${r['TotalRevenue']:,.2f} | {r['RevenueSharePct']:.1f}% | ${r['AvgMonetary']:,.2f} | "
        f"{r['AvgFrequency']:.1f} | {r['AvgRecencyDays']:.0f}d |"
        for _, r in segment_summary_df.iterrows()
    )

    insights_md = f"""# Executive Insights Summary — Customer RFM Segmentation

## 1. Cohort Overview
- **Active Segmented Customers:** {len(rfm_df):,}
- **Total Net Revenue:** ${total_rev:,.2f}
- **Pareto Concentration:** The top 20% of customers ({top_20_n:,} buyers) generate **${top_20_rev:,.2f} ({top_20_share:.1f}%)** of total net revenue.
- **Single-Order Cohort:** {single_order_total:,} customers ({single_order_pct:.1f}%) have placed only 1 order so far, representing the single largest conversion opportunity into repeat buyers.

## 2. Segment Performance Breakdown

| Segment | Customers | Cust % | Net Revenue | Rev % | Avg Spend | Avg Orders | Avg Recency |
|---|---:|---:|---:|---:|---:|---:|---:|
{seg_table_rows}

## 3. Key Analytical Findings

1. **Champions Drive Disproportionate Value:** Champions make up **{champions_row['CustomerSharePct']:.1f}%** of the customer base ({int(champions_row['CustomerCount']):,} customers) yet deliver **{champions_row['RevenueSharePct']:.1f}%** of revenue (${champions_row['TotalRevenue']:,.2f}) with an average spend of **${champions_row['AvgMonetary']:,.2f}**.
2. **High-Value Win-Back Opportunity in "At Risk":** {int(at_risk_row['CustomerCount']):,} At Risk customers represent **${at_risk_row['TotalRevenue']:,.2f} ({at_risk_row['RevenueSharePct']:.1f}%)** of historical revenue, averaging {at_risk_row['AvgFrequency']:.1f} orders before going inactive (~{at_risk_row['AvgRecencyDays']:.0f} days since last order). Retaining even 15% recovers substantial recurring revenue.
3. **Second-Order Nurture Pool ("Potential Loyalists"):** {int(pot_row['CustomerCount']):,} recent buyers ({pot_row['CustomerSharePct']:.1f}%) have purchased recently (avg {pot_row['AvgRecencyDays']:.0f} days) with low frequency ({pot_row['AvgFrequency']:.1f} orders). Targeted 14-day post-purchase onboarding can lift them into Loyal Customers.
4. **Top Revenue Geographies:**
{country_lines}

## 4. Recommended CRM & Marketing Actions

| Target Segment | Priority | Recommended Campaign | Expected KPI Impact |
|---|---|---|---|
| **Champions** | Retain | Early-access drops, VIP tier perks, referral incentives (avoid heavy discounting) | Protect margin & 90-day retention |
| **At Risk** | Win-Back | Personalized "We miss you" dynamic bundle + time-bound 10-15% incentive | Reactivate 12-18% of lapsed high-LTV buyers |
| **Potential Loyalists** | Convert | Second-order trigger email within 14 days with complementary category cross-sell | Increase 2nd-order conversion rate |
| **Loyal Customers** | Expand | Loyalty points multiplier & annual subscription / bundle upsell | Lift Average Order Value (AOV) |
| **Lost / Hibernating** | Suppress | Automated low-cost quarterly check-in; exclude from paid retargeting | Reduce wasted ad spend |
"""
    (reports_dir / "INSIGHTS_SUMMARY.md").write_text(insights_md, encoding="utf-8")


def run_full_pipeline(
    raw_path: Path = RAW_DATA_PATH,
    processed_dir: Path = PROCESSED_DIR,
    reports_dir: Path = REPORTS_DIR,
    sqlite_path: Path = SQLITE_DB_PATH,
) -> dict[str, Any]:
    """Execute full cleaning, Python RFM, SQLite NTILE parity, 20-customer verification, and exports."""
    from src.verify_rfm import verify_sample_customers, write_verification_report

    if not raw_path.exists():
        from src.generate_data import generate_raw_transactions

        generate_raw_transactions(raw_path)

    raw_df = pd.read_csv(raw_path, dtype={"CustomerID": str, "InvoiceNo": str, "StockCode": str})
    fact_df, audit, quarantined_rows_df = clean_transactions(raw_df)
    rfm_df, quarantined_refund_custs = compute_rfm_python(fact_df)

    audit.refund_only_customers_quarantined = len(quarantined_refund_custs)
    audit.active_rfm_customers = len(rfm_df)
    audit.rfm_net_monetary_total = round(float(rfm_df["Monetary"].sum()), 2)

    sql_rfm_df = export_star_schema_and_sqlite(fact_df, rfm_df, processed_dir, sqlite_path)

    # Verify 100% Python vs SQLite NTILE(5) parity across ALL customers
    merged_parity = rfm_df[
        ["CustomerID", "RecencyDays", "Frequency", "Monetary", "R_Score", "F_Score", "M_Score", "Segment"]
    ].merge(
        sql_rfm_df[
            ["CustomerID", "RecencyDays", "Frequency", "Monetary", "R_Score", "F_Score", "M_Score", "Segment"]
        ],
        on="CustomerID",
        suffixes=("_py", "_sql"),
    )
    if len(merged_parity) != len(rfm_df):
        raise AssertionError(
            f"Customer count mismatch: Python={len(rfm_df)} vs SQLite={len(merged_parity)}"
        )
    for col in ["RecencyDays", "Frequency", "R_Score", "F_Score", "M_Score", "Segment"]:
        mismatches = merged_parity[merged_parity[f"{col}_py"] != merged_parity[f"{col}_sql"]]
        if len(mismatches) > 0:
            raise AssertionError(f"Python vs SQLite parity mismatch on {col}: {len(mismatches)} rows")

    monetary_diff = (merged_parity["Monetary_py"] - merged_parity["Monetary_sql"]).abs().max()
    if monetary_diff > 0.01:
        raise AssertionError(f"Monetary mismatch between Python and SQLite: max diff={monetary_diff}")

    segment_summary_df = build_segment_summary(rfm_df)
    segment_summary_df.to_csv(processed_dir / "segment_summary.csv", index=False)

    verification_df = verify_sample_customers(fact_df, rfm_df, sql_rfm_df, n_samples=20)
    write_verification_report(verification_df, reports_dir)

    write_data_quality_and_insights_reports(
        fact_df,
        rfm_df,
        segment_summary_df,
        quarantined_rows_df,
        quarantined_refund_custs,
        audit,
        reports_dir,
    )

    payload = build_dashboard_payload(fact_df, rfm_df, segment_summary_df, audit, verification_df)
    (processed_dir / "dashboard_payload.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )
    return {
        "audit": audit,
        "fact_df": fact_df,
        "rfm_df": rfm_df,
        "sql_rfm_df": sql_rfm_df,
        "segment_summary_df": segment_summary_df,
        "verification_df": verification_df,
        "payload": payload,
    }


if __name__ == "__main__":
    results = run_full_pipeline()
    audit = results["audit"]
    print(f"Pipeline complete: {audit.active_rfm_customers:,} customers segmented across 7 segments.")
    print(f"Python == SQLite NTILE(5) 100% parity verified across all {audit.active_rfm_customers:,} customers.")
    print(f"20-customer independent hand-check verified: {len(results['verification_df'])} / 20 passed.")
