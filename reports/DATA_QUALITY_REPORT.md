# Data Quality & Reconciliation Report

## 1. Raw-to-Clean Row Funnel

| Stage | Row Count | Notes |
|---|---:|---|
| Raw input rows (`online_retail_transactions.csv`) | 13,705 | Includes intentional dirty test cases |
| Exact duplicates removed | -94 | Deduplicated across all raw columns |
| Missing `CustomerID` rows quarantined | -280 | Guest checkouts cannot be tracked in customer RFM |
| Non-positive `UnitPrice` rows quarantined | -45 | Zero or negative prices removed |
| Zero `Quantity` rows quarantined | -0 | Non-transactional lines |
| Invalid `InvoiceDate` rows quarantined | -0 | Unparseable timestamps |
| **Clean transaction rows (`fact_transactions`)** | **13,286** | **100% valid customer transactions** |

## 2. Standardization & Edge-Case Handling

- **Country Standardization:** Normalized **29** country values (whitespace trimming and alias mapping such as `USA` -> `United States`, `united kingdom` -> `United Kingdom`).
- **Mixed Date Formats:** Parsed **40** `DD/MM/YYYY HH:MM` timestamps alongside standard ISO `YYYY-MM-DD HH:MM:SS` records.
- **Refund / Cancellation Lines:** Retained **183** cancellation lines (`InvoiceNo` starting with `C`, negative `Quantity`) to compute **Net Monetary Spend = Gross Sales - Refunds** accurately.
- **Full-Refund Customers Quarantined:** **3** customers (`C99001, C99002, C99003`) had 100% refunded spend (`Net Monetary <= 0`) and were separated into `reports/quarantined_refund_customers.csv`.

## 3. Financial Reconciliation

| Metric | Amount (USD) |
|---|---:|
| Gross Positive Sales (`13,103` lines) | $1,613,577.70 |
| Total Refunds / Cancellations (`183` lines) | -$10,843.93 |
| Net Sales in `fact_transactions` | $1,602,733.77 |
| Active RFM Cohort Net Monetary (`1,200` customers) | $1,602,733.77 |
| Reconciliation Difference | $0.00 |
