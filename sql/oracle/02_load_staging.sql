-- ============================================================================
-- Oracle SQL: Staging Cleansing & Star Schema Load
-- ============================================================================

-- 1. Load Dimension: Product
MERGE INTO dim_product tgt
USING (
    SELECT DISTINCT
        TRIM(stock_code) AS stock_code,
        MAX(TRIM(description)) AS description,
        MAX(TRIM(category)) AS category
    FROM stg_online_retail
    WHERE stock_code IS NOT NULL
    GROUP BY TRIM(stock_code)
) src
ON (tgt.stock_code = src.stock_code)
WHEN NOT MATCHED THEN
    INSERT (stock_code, description, category)
    VALUES (src.stock_code, src.description, src.category);

-- 2. Clean Staging CTE -> Load Dimension: Customer & Date, then Fact
-- Handles: duplicate removal, NULL customer_id, unit_price <= 0, mixed date formats, country normalization
INSERT INTO dim_date (
    date_key, full_date, year_num, quarter_num, month_num,
    month_name, year_month, day_of_week, is_weekend
)
WITH parsed_dates AS (
    SELECT DISTINCT
        TRUNC(
            CASE
                WHEN REGEXP_LIKE(TRIM(invoice_date), '^\d{4}-\d{2}-\d{2}')
                THEN TO_DATE(SUBSTR(TRIM(invoice_date), 1, 19), 'YYYY-MM-DD HH24:MI:SS')
                ELSE TO_DATE(SUBSTR(TRIM(invoice_date), 1, 16), 'DD/MM/YYYY HH24:MI')
            END
        ) AS d
    FROM stg_online_retail
    WHERE customer_id IS NOT NULL
      AND unit_price > 0
      AND quantity <> 0
)
SELECT
    TO_NUMBER(TO_CHAR(d, 'YYYYMMDD')) AS date_key,
    d AS full_date,
    EXTRACT(YEAR FROM d) AS year_num,
    TO_NUMBER(TO_CHAR(d, 'Q')) AS quarter_num,
    EXTRACT(MONTH FROM d) AS month_num,
    TO_CHAR(d, 'Mon') AS month_name,
    TO_CHAR(d, 'YYYY-MM') AS year_month,
    RTRIM(TO_CHAR(d, 'Day')) AS day_of_week,
    CASE WHEN TO_CHAR(d, 'DY', 'NLS_DATE_LANGUAGE=ENGLISH') IN ('SAT', 'SUN') THEN 1 ELSE 0 END AS is_weekend
FROM parsed_dates p
WHERE NOT EXISTS (
    SELECT 1 FROM dim_date dd WHERE dd.date_key = TO_NUMBER(TO_CHAR(p.d, 'YYYYMMDD'))
);

-- 3. Populate DIM_CUSTOMER (active net-positive spend customers)
INSERT INTO dim_customer (
    customer_id, country, preferred_channel, first_purchase_date, last_purchase_date
)
WITH dedup_stg AS (
    SELECT DISTINCT
        TRIM(invoice_no) AS invoice_no,
        TRIM(stock_code) AS stock_code,
        quantity,
        unit_price,
        TRIM(customer_id) AS customer_id,
        CASE LOWER(TRIM(country))
            WHEN 'uk' THEN 'United Kingdom'
            WHEN 'united kingdom' THEN 'United Kingdom'
            WHEN 'usa' THEN 'United States'
            WHEN 'united states' THEN 'United States'
            ELSE INITCAP(TRIM(country))
        END AS country,
        TRIM(channel) AS channel,
        CASE
            WHEN REGEXP_LIKE(TRIM(invoice_date), '^\d{4}-\d{2}-\d{2}')
            THEN TO_TIMESTAMP(SUBSTR(TRIM(invoice_date), 1, 19), 'YYYY-MM-DD HH24:MI:SS')
            ELSE TO_TIMESTAMP(SUBSTR(TRIM(invoice_date), 1, 16), 'DD/MM/YYYY HH24:MI')
        END AS inv_ts
    FROM stg_online_retail
    WHERE TRIM(customer_id) IS NOT NULL
      AND unit_price > 0
      AND quantity <> 0
)
SELECT
    customer_id,
    STATS_MODE(country) AS country,
    STATS_MODE(channel) AS preferred_channel,
    CAST(MIN(CASE WHEN SUBSTR(invoice_no, 1, 1) <> 'C' AND quantity > 0 THEN inv_ts END) AS DATE),
    CAST(MAX(CASE WHEN SUBSTR(invoice_no, 1, 1) <> 'C' AND quantity > 0 THEN inv_ts END) AS DATE)
FROM dedup_stg
GROUP BY customer_id
HAVING SUM(quantity * unit_price) > 0;

-- 4. Populate FACT_TRANSACTIONS
INSERT INTO fact_transactions (
    invoice_no, customer_id, stock_code, date_key,
    invoice_timestamp, quantity, unit_price, line_total,
    is_cancellation, country, channel
)
WITH dedup_stg AS (
    SELECT DISTINCT
        TRIM(invoice_no) AS invoice_no,
        TRIM(stock_code) AS stock_code,
        quantity,
        unit_price,
        TRIM(customer_id) AS customer_id,
        CASE LOWER(TRIM(country))
            WHEN 'uk' THEN 'United Kingdom'
            WHEN 'united kingdom' THEN 'United Kingdom'
            WHEN 'usa' THEN 'United States'
            WHEN 'united states' THEN 'United States'
            ELSE INITCAP(TRIM(country))
        END AS country,
        TRIM(channel) AS channel,
        CASE
            WHEN REGEXP_LIKE(TRIM(invoice_date), '^\d{4}-\d{2}-\d{2}')
            THEN TO_TIMESTAMP(SUBSTR(TRIM(invoice_date), 1, 19), 'YYYY-MM-DD HH24:MI:SS')
            ELSE TO_TIMESTAMP(SUBSTR(TRIM(invoice_date), 1, 16), 'DD/MM/YYYY HH24:MI')
        END AS inv_ts
    FROM stg_online_retail
    WHERE TRIM(customer_id) IS NOT NULL
      AND unit_price > 0
      AND quantity <> 0
)
SELECT
    s.invoice_no,
    s.customer_id,
    s.stock_code,
    TO_NUMBER(TO_CHAR(s.inv_ts, 'YYYYMMDD')) AS date_key,
    s.inv_ts,
    s.quantity,
    s.unit_price,
    ROUND(s.quantity * s.unit_price, 2) AS line_total,
    CASE WHEN SUBSTR(s.invoice_no, 1, 1) = 'C' OR s.quantity < 0 THEN 1 ELSE 0 END AS is_cancellation,
    s.country,
    s.channel
FROM dedup_stg s
JOIN dim_customer dc ON dc.customer_id = s.customer_id;

COMMIT;
