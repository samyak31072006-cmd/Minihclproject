# Problem Statement & KPI Definitions

## 1. Business Problem Statement

An omnichannel retail business generates thousands of transactions across Web Store, Mobile App, and Marketplace channels across 7 international markets. Without structured customer segmentation, marketing campaigns treat one-time discount shoppers, loyal repeat buyers, and lapsing high-value customers identically — wasting promotional margin on loyal buyers while failing to intervene early when high-LTV customers begin churning.

**Objective:** Build an end-to-end, reconciled **RFM (Recency, Frequency, Monetary)** analytics pipeline in Python and SQL that:
1. Cleans and audits raw transaction logs (handling missing customer IDs, duplicates, pricing anomalies, mixed date formats, and refunds/cancellations).
2. Scores every active customer on a **1–5 quintile scale** (`NTILE(5)`) with deterministic tie-breaking across Python (`pandas`) and SQL (`Oracle` / `SQLite`).
3. Maps every customer into **7 mutually exclusive, actionable business segments**.
4. Powers an interactive executive dashboard for revenue concentration, churn-risk sizing, and CRM campaign targeting.

## 2. Core KPI Definitions

| KPI | Formula / Definition | Business Interpretation |
|---|---|---|
| **Snapshot Date** | `MAX(InvoiceTimestamp) normalized + 1 day` | Reference anchor date (`2025-11-21`) ensuring `RecencyDays >= 1`. |
| **Recency (`R`)** | `SnapshotDate - MAX(Non-Cancelled InvoiceDate)` (in days) | Lower is better (more recent buyer). Scored `5` = freshest quintile, `1` = stalest. |
| **Frequency (`F`)** | `COUNT(DISTINCT Non-Cancelled InvoiceNo)` | Number of completed purchase orders. Scored `5` = highest repeat order count. |
| **Monetary (`M`)** | `Gross Positive Sales - ABS(Cancelled/Refund LineTotal)` | Net revenue contribution per customer after refunds. Scored `5` = highest net spend. |
| **Average Order Value (AOV)** | `Monetary / Frequency` | Average net basket value per completed order. |
| **Customer Share (%)** | `(Segment Customers / Total Active Customers) * 100` | Population distribution across segments. |
| **Revenue Share (%)** | `(Segment Net Revenue / Total Net Revenue) * 100` | Revenue concentration (Pareto check). |
| **Single-Order Rate (%)** | `COUNT(Frequency = 1) / Total Active Customers * 100` | Share of customers needing second-order onboarding. |

## 3. RFM Segmentation Rules (Mutually Exclusive, Collectively Exhaustive)

Evaluated in strict priority order over `(R_Score, F_Score, M_Score) in {1..5}^3`:

1. **Champions:** `R >= 4 AND F >= 4 AND M >= 4`
2. **Loyal Customers:** `R >= 3 AND F >= 3 AND M >= 3`
3. **Potential Loyalists:** `R >= 4` (remaining recent customers, including new single-order buyers)
4. **Need Attention:** `R = 3` (remaining mid-recency customers)
5. **At Risk:** `R <= 2 AND (F >= 3 OR M >= 3)` (historically active or high-spend buyers going cold)
6. **Hibernating:** `R = 2` (`F <= 2 AND M <= 2`)
7. **Lost:** `R = 1` (`F <= 2 AND M <= 2`)
