-- ============================================================================
-- Oracle SQL: RFM Scoring with NTILE(5) Window Functions & Segment Aggregates
-- ============================================================================

-- 1. Populate AGG_CUSTOMER_RFM using deterministic NTILE(5) tie-breaking
TRUNCATE TABLE agg_customer_rfm;

INSERT INTO agg_customer_rfm (
    customer_id, country, recency_days, frequency, monetary,
    r_score, f_score, m_score, rfm_code, segment, snapshot_date
)
WITH snapshot_ref AS (
    SELECT TRUNC(MAX(CAST(invoice_timestamp AS DATE))) + 1 AS snap_dt
    FROM fact_transactions
),
customer_metrics AS (
    SELECT
        ft.customer_id,
        MAX(dc.country) AS country,
        TRUNC(sr.snap_dt - MAX(CASE WHEN ft.is_cancellation = 0 THEN CAST(ft.invoice_timestamp AS DATE) END)) AS recency_days,
        COUNT(DISTINCT CASE WHEN ft.is_cancellation = 0 THEN ft.invoice_no END) AS frequency,
        ROUND(SUM(ft.line_total), 2) AS monetary,
        sr.snap_dt AS snapshot_date
    FROM fact_transactions ft
    JOIN dim_customer dc ON dc.customer_id = ft.customer_id
    CROSS JOIN snapshot_ref sr
    GROUP BY ft.customer_id, sr.snap_dt
    HAVING SUM(ft.line_total) > 0
       AND COUNT(DISTINCT CASE WHEN ft.is_cancellation = 0 THEN ft.invoice_no END) > 0
),
rfm_scores AS (
    SELECT
        customer_id,
        country,
        recency_days,
        frequency,
        monetary,
        snapshot_date,
        NTILE(5) OVER (ORDER BY recency_days DESC, customer_id ASC) AS r_score,
        NTILE(5) OVER (ORDER BY frequency ASC, customer_id ASC)     AS f_score,
        NTILE(5) OVER (ORDER BY monetary ASC, customer_id ASC)      AS m_score
    FROM customer_metrics
)
SELECT
    customer_id,
    country,
    recency_days,
    frequency,
    monetary,
    r_score,
    f_score,
    m_score,
    TO_CHAR(r_score) || TO_CHAR(f_score) || TO_CHAR(m_score) AS rfm_code,
    CASE
        WHEN r_score >= 4 AND f_score >= 4 AND m_score >= 4 THEN 'Champions'
        WHEN r_score >= 3 AND f_score >= 3 AND m_score >= 3 THEN 'Loyal Customers'
        WHEN r_score >= 4 THEN 'Potential Loyalists'
        WHEN r_score = 3 THEN 'Need Attention'
        WHEN r_score <= 2 AND (f_score >= 3 OR m_score >= 3) THEN 'At Risk'
        WHEN r_score = 2 THEN 'Hibernating'
        ELSE 'Lost'
    END AS segment,
    snapshot_date
FROM rfm_scores;

COMMIT;

-- 2. Segment Size, Revenue & Share Aggregates
SELECT
    segment,
    COUNT(*) AS customer_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS customer_share_pct,
    ROUND(SUM(monetary), 2) AS total_revenue,
    ROUND(SUM(monetary) * 100.0 / SUM(SUM(monetary)) OVER (), 2) AS revenue_share_pct,
    ROUND(AVG(monetary), 2) AS avg_monetary,
    ROUND(AVG(frequency), 2) AS avg_frequency,
    ROUND(AVG(recency_days), 1) AS avg_recency_days
FROM agg_customer_rfm
GROUP BY segment
ORDER BY total_revenue DESC;

-- 3. Country-by-Segment Revenue Matrix
SELECT
    country,
    segment,
    COUNT(*) AS customer_count,
    ROUND(SUM(monetary), 2) AS total_revenue
FROM agg_customer_rfm
GROUP BY country, segment
ORDER BY country ASC, total_revenue DESC;

-- 4. Top 10 Customers per Segment (Window Function DENSE_RANK)
SELECT *
FROM (
    SELECT
        segment,
        customer_id,
        country,
        recency_days,
        frequency,
        monetary,
        rfm_code,
        DENSE_RANK() OVER (PARTITION BY segment ORDER BY monetary DESC, customer_id ASC) AS seg_rank
    FROM agg_customer_rfm
)
WHERE seg_rank <= 10
ORDER BY segment, seg_rank;
