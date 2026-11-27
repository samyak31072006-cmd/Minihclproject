-- ============================================================================
-- Oracle SQL: Analytical Views for Power BI / BI Tool Consumption
-- ============================================================================

CREATE OR REPLACE VIEW vw_rfm_segment_kpis AS
SELECT
    segment,
    COUNT(*) AS customer_count,
    ROUND(COUNT(*) * 100.0 / NULLIF(SUM(COUNT(*)) OVER (), 0), 2) AS customer_share_pct,
    ROUND(SUM(monetary), 2) AS net_revenue,
    ROUND(SUM(monetary) * 100.0 / NULLIF(SUM(SUM(monetary)) OVER (), 0), 2) AS revenue_share_pct,
    ROUND(AVG(monetary), 2) AS avg_customer_ltv,
    ROUND(AVG(frequency), 2) AS avg_order_frequency,
    ROUND(AVG(recency_days), 1) AS avg_recency_days,
    SUM(CASE WHEN frequency = 1 THEN 1 ELSE 0 END) AS single_order_customers
FROM agg_customer_rfm
GROUP BY segment;

CREATE OR REPLACE VIEW vw_monthly_segment_revenue AS
SELECT
    dd.year_month,
    rfm.segment,
    COUNT(DISTINCT ft.customer_id) AS active_customers,
    COUNT(DISTINCT CASE WHEN ft.is_cancellation = 0 THEN ft.invoice_no END) AS orders_count,
    ROUND(SUM(CASE WHEN ft.is_cancellation = 0 THEN ft.line_total ELSE 0 END), 2) AS gross_sales,
    ROUND(ABS(SUM(CASE WHEN ft.is_cancellation = 1 THEN ft.line_total ELSE 0 END)), 2) AS refund_amount,
    ROUND(SUM(ft.line_total), 2) AS net_revenue
FROM fact_transactions ft
JOIN dim_date dd ON dd.date_key = ft.date_key
JOIN agg_customer_rfm rfm ON rfm.customer_id = ft.customer_id
GROUP BY dd.year_month, rfm.segment;

CREATE OR REPLACE VIEW vw_rfm_heatmap_cells AS
SELECT
    r_score,
    f_score,
    COUNT(*) AS customer_count,
    ROUND(AVG(monetary), 2) AS avg_monetary,
    ROUND(SUM(monetary), 2) AS total_revenue
FROM agg_customer_rfm
GROUP BY r_score, f_score;
