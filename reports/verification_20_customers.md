# 20-Customer Independent RFM Verification Report

**Result:** **20 / 20 PASS (100% Match)** across:
1. Pure-Python scalar recalculation from cleaned `fact_transactions`
2. Vectorized `pandas` RFM pipeline (`src/rfm_pipeline.py`)
3. SQLite `NTILE(5) OVER (...)` SQL query (`agg_customer_rfm_sql`)

| CustomerID | Recency (Days) | Frequency | Net Monetary | Python RFM | SQL RFM | Segment | Refund Adjusted | Status |
|---|---:|---:|---:|---|---|---|---|---|
| C10001 | 12 | 1 | $100.00 | `511` | `511` | Potential Loyalists | No | **PASS** |
| C10002 | 12 | 1 | $100.00 | `511` | `511` | Potential Loyalists | No | **PASS** |
| C10007 | 90 | 1 | $100.00 | `311` | `311` | Need Attention | No | **PASS** |
| C10013 | 25 | 3 | $750.64 | `422` | `422` | Potential Loyalists | No | **PASS** |
| C10022 | 25 | 4 | $1,698.92 | `434` | `434` | Loyal Customers | Yes | **PASS** |
| C10035 | 252 | 2 | $453.05 | `112` | `112` | Lost | Yes | **PASS** |
| C10039 | 41 | 5 | $775.15 | `442` | `442` | Potential Loyalists | Yes | **PASS** |
| C10051 | 127 | 2 | $974.42 | `213` | `213` | At Risk | Yes | **PASS** |
| C10729 | 3 | 15 | $6,164.09 | `555` | `555` | Champions | No | **PASS** |
| C10658 | 22 | 16 | $6,139.48 | `555` | `555` | Champions | No | **PASS** |
| C10297 | 88 | 8 | $3,441.11 | `355` | `355` | Loyal Customers | No | **PASS** |
| C10986 | 88 | 8 | $3,026.05 | `355` | `355` | Loyal Customers | Yes | **PASS** |
| C10902 | 273 | 6 | $3,293.23 | `145` | `145` | At Risk | No | **PASS** |
| C10259 | 228 | 6 | $2,989.00 | `145` | `145` | At Risk | Yes | **PASS** |
| C11118 | 14 | 2 | $1,546.63 | `524` | `524` | Potential Loyalists | No | **PASS** |
| C10014 | 25 | 3 | $1,355.68 | `424` | `424` | Potential Loyalists | No | **PASS** |
| C10214 | 93 | 3 | $1,328.28 | `324` | `324` | Need Attention | No | **PASS** |
| C11019 | 98 | 2 | $1,301.37 | `324` | `324` | Need Attention | Yes | **PASS** |
| C11143 | 302 | 2 | $804.55 | `122` | `122` | Lost | No | **PASS** |
| C10978 | 336 | 1 | $793.81 | `112` | `112` | Lost | No | **PASS** |
