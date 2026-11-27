-- ============================================================================
-- Oracle SQL DDL: Star Schema for Customer Segmentation using RFM
-- Target RDBMS: Oracle 19c / 21c / 23ai
-- ============================================================================

-- Clean re-runnable drops (safe in Oracle 23ai or PL/SQL block for 19c/21c)
BEGIN
    FOR t IN (
        SELECT table_name FROM user_tables
        WHERE table_name IN (
            'FACT_TRANSACTIONS', 'AGG_CUSTOMER_RFM',
            'DIM_CUSTOMER', 'DIM_PRODUCT', 'DIM_DATE', 'STG_ONLINE_RETAIL'
        )
    ) LOOP
        EXECUTE IMMEDIATE 'DROP TABLE ' || t.table_name || ' CASCADE CONSTRAINTS PURGE';
    END LOOP;
END;
/

-- 1. Raw Staging Table (for SQL*Loader / External Table ingestion)
CREATE TABLE stg_online_retail (
    invoice_no      VARCHAR2(20),
    stock_code      VARCHAR2(20),
    description     VARCHAR2(200),
    category        VARCHAR2(60),
    quantity        NUMBER(10),
    invoice_date    VARCHAR2(30),
    unit_price      NUMBER(12, 2),
    customer_id     VARCHAR2(20),
    country         VARCHAR2(60),
    channel         VARCHAR2(40)
);

-- 2. Dimension: Customer
CREATE TABLE dim_customer (
    customer_id         VARCHAR2(20)  PRIMARY KEY,
    country             VARCHAR2(60)  NOT NULL,
    preferred_channel   VARCHAR2(40)  NOT NULL,
    first_purchase_date DATE          NOT NULL,
    last_purchase_date  DATE          NOT NULL,
    segment             VARCHAR2(40)
);

-- 3. Dimension: Product
CREATE TABLE dim_product (
    stock_code   VARCHAR2(20)   PRIMARY KEY,
    description  VARCHAR2(200)  NOT NULL,
    category     VARCHAR2(60)   NOT NULL
);

-- 4. Dimension: Date
CREATE TABLE dim_date (
    date_key      NUMBER(8)     PRIMARY KEY,
    full_date     DATE          NOT NULL,
    year_num      NUMBER(4)     NOT NULL,
    quarter_num   NUMBER(1)     NOT NULL,
    month_num     NUMBER(2)     NOT NULL,
    month_name    VARCHAR2(10)  NOT NULL,
    year_month    VARCHAR2(7)   NOT NULL,
    day_of_week   VARCHAR2(15)  NOT NULL,
    is_weekend    NUMBER(1)     CHECK (is_weekend IN (0, 1))
);

-- 5. Fact Table: Cleaned Transactions
CREATE TABLE fact_transactions (
    transaction_sk    NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    invoice_no        VARCHAR2(20)  NOT NULL,
    customer_id       VARCHAR2(20)  NOT NULL REFERENCES dim_customer(customer_id),
    stock_code        VARCHAR2(20)  NOT NULL REFERENCES dim_product(stock_code),
    date_key          NUMBER(8)     NOT NULL REFERENCES dim_date(date_key),
    invoice_timestamp TIMESTAMP     NOT NULL,
    quantity          NUMBER(10)    NOT NULL CHECK (quantity <> 0),
    unit_price        NUMBER(12, 2) NOT NULL CHECK (unit_price > 0),
    line_total        NUMBER(14, 2) NOT NULL,
    is_cancellation   NUMBER(1)     NOT NULL CHECK (is_cancellation IN (0, 1)),
    country           VARCHAR2(60)  NOT NULL,
    channel           VARCHAR2(40)  NOT NULL
);

CREATE INDEX idx_fact_cust ON fact_transactions(customer_id);
CREATE INDEX idx_fact_date ON fact_transactions(date_key);
CREATE INDEX idx_fact_prod ON fact_transactions(stock_code);

-- 6. Aggregate Mart: Customer RFM Scores & Segments
CREATE TABLE agg_customer_rfm (
    customer_id      VARCHAR2(20)  PRIMARY KEY REFERENCES dim_customer(customer_id),
    country          VARCHAR2(60)  NOT NULL,
    recency_days     NUMBER(6)     NOT NULL,
    frequency        NUMBER(6)     NOT NULL,
    monetary         NUMBER(14, 2) NOT NULL,
    r_score          NUMBER(1)     NOT NULL CHECK (r_score BETWEEN 1 AND 5),
    f_score          NUMBER(1)     NOT NULL CHECK (f_score BETWEEN 1 AND 5),
    m_score          NUMBER(1)     NOT NULL CHECK (m_score BETWEEN 1 AND 5),
    rfm_code         VARCHAR2(3)   NOT NULL,
    segment          VARCHAR2(40)  NOT NULL,
    snapshot_date    DATE          NOT NULL
);
