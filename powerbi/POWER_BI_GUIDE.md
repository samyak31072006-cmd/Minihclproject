# Power BI Desktop Integration & DAX Guide

Because Power BI Desktop (`.pbix`) runs on Windows, this repository provides **ready-to-import Star Schema CSVs** in `data/processed/` alongside a live cross-platform web dashboard (`docs/index.html` and `streamlit_app.py`).

## 1. Tables to Import

Load these 5 CSV files from `data/processed/` into Power BI Desktop:
1. `fact_transactions.csv` (Fact table)
2. `dim_customer.csv` (Dimension)
3. `dim_product.csv` (Dimension)
4. `dim_date.csv` (Date table — mark as Date Table on `FullDate`)
5. `rfm_customer_segments.csv` (Customer RFM Mart)

## 2. Star Schema Relationships

- `dim_customer[CustomerID]` (1) -> (*) `fact_transactions[CustomerID]`
- `dim_product[StockCode]` (1) -> (*) `fact_transactions[StockCode]`
- `dim_date[DateKey]` (1) -> (*) `fact_transactions[DateKey]`
- `dim_customer[CustomerID]` (1) <-> (1) `rfm_customer_segments[CustomerID]`

## 3. Recommended DAX Measures

```dax
Total Net Revenue = SUM(fact_transactions[LineTotal])

Gross Sales =
CALCULATE(
    SUM(fact_transactions[LineTotal]),
    fact_transactions[IsCancellation] = 0
)

Refund Amount =
ABS(
    CALCULATE(
        SUM(fact_transactions[LineTotal]),
        fact_transactions[IsCancellation] = 1
    )
)

Active Customers = DISTINCTCOUNT(rfm_customer_segments[CustomerID])

Completed Orders =
CALCULATE(
    DISTINCTCOUNT(fact_transactions[InvoiceNo]),
    fact_transactions[IsCancellation] = 0
)

Avg Customer LTV = AVERAGE(rfm_customer_segments[Monetary])

Customer Share % =
DIVIDE(
    [Active Customers],
    CALCULATE([Active Customers], ALL(rfm_customer_segments[Segment]))
)

Revenue Share % =
DIVIDE(
    SUM(rfm_customer_segments[Monetary]),
    CALCULATE(SUM(rfm_customer_segments[Monetary]), ALL(rfm_customer_segments[Segment]))
)
```

## 4. Recommended Report Pages & Slicers
- **Slicers:** `dim_customer[Segment]`, `dim_customer[Country]`, `dim_customer[PreferredChannel]`, `dim_date[YearMonth]`
- **Page 1 (Executive Overview):** 5 KPI Cards, Segment Customer vs Revenue Share Clustered Bar, Treemap by Segment, Monthly Net Revenue Trend by Segment.
- **Page 2 (RFM Deep Dive & Drill-Down):** R-Score vs F-Score Matrix Heatmap, Recency vs Monetary Scatter Plot, Customer Drill-Through Table (`CustomerID`, `RFM_Code`, `RecencyDays`, `Frequency`, `Monetary`).
