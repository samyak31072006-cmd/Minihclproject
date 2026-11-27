# Data Warehouse Star Schema & Entity-Relationship Design

The analytical data model follows a Kimball **Star Schema** centered on `FACT_TRANSACTIONS` and an aggregated mart `AGG_CUSTOMER_RFM`, exported identically as CSVs (`data/processed/`), a runnable SQLite database (`data/processed/rfm_analytics.db`), and Oracle DDL scripts (`sql/oracle/01_ddl_star_schema.sql`).

```mermaid
erDiagram
    DIM_CUSTOMER ||--o{ FACT_TRANSACTIONS : "places"
    DIM_PRODUCT  ||--o{ FACT_TRANSACTIONS : "included_in"
    DIM_DATE     ||--o{ FACT_TRANSACTIONS : "occurs_on"
    DIM_CUSTOMER ||--|| AGG_CUSTOMER_RFM  : "scored_in"

    DIM_CUSTOMER {
        varchar customer_id PK
        varchar country
        varchar preferred_channel
        date first_purchase_date
        date last_purchase_date
        varchar segment
    }

    DIM_PRODUCT {
        varchar stock_code PK
        varchar description
        varchar category
    }

    DIM_DATE {
        int date_key PK
        date full_date
        int year_num
        int quarter_num
        int month_num
        varchar month_name
        varchar year_month
        varchar day_of_week
        int is_weekend
    }

    FACT_TRANSACTIONS {
        bigint transaction_sk PK
        varchar invoice_no
        varchar customer_id FK
        varchar stock_code FK
        int date_key FK
        timestamp invoice_timestamp
        int quantity
        decimal unit_price
        decimal line_total
        int is_cancellation
        varchar country
        varchar channel
    }

    AGG_CUSTOMER_RFM {
        varchar customer_id PK
        varchar country
        int recency_days
        int frequency
        decimal monetary
        int r_score
        int f_score
        int m_score
        varchar rfm_code
        varchar segment
        date snapshot_date
    }
```

## Grain & Modeling Notes

- **`FACT_TRANSACTIONS` Grain:** One cleaned invoice line item (`InvoiceNo` + `StockCode`), retaining both positive sales (`IsCancellation = 0`) and refund/cancellation lines (`IsCancellation = 1`, `Quantity < 0`) so Net Revenue reconciles without losing auditability.
- **`AGG_CUSTOMER_RFM` Grain:** One row per active net-positive customer (`Monetary > 0` and `Frequency >= 1`), containing raw RFM metrics, deterministic `NTILE(5)` quintile scores, and assigned segment label.
- **Quarantine Separation:** Guest checkouts (missing `CustomerID`), duplicate lines, zero/negative `UnitPrice` anomalies, and 100%-refunded accounts (`Monetary <= 0`) are logged in `reports/quarantined_raw_rows.csv` and `reports/quarantined_refund_customers.csv`.
