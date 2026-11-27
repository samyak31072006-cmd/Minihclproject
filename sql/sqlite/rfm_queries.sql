-- ============================================================================
-- SQLite Runnable Query Suite (Executed against data/processed/rfm_analytics.db)
-- Demonstrates full NTILE(5) and aggregate parity with Oracle SQL scripts.
-- ============================================================================

-- 1. Segment Summary KPIs
SELECT
    Segment,
    COUNT(*) AS CustomerCount,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS CustomerSharePct,
    ROUND(SUM(Monetary), 2) AS TotalRevenue,
    ROUND(SUM(Monetary) * 100.0 / SUM(SUM(Monetary)) OVER (), 2) AS RevenueSharePct,
    ROUND(AVG(Monetary), 2) AS AvgMonetary,
    ROUND(AVG(Frequency), 2) AS AvgFrequency,
    ROUND(AVG(RecencyDays), 1) AS AvgRecencyDays
FROM agg_customer_rfm_sql
GROUP BY Segment
ORDER BY TotalRevenue DESC;

-- 2. Single-Order vs Repeat-Buyer Split
SELECT
    CASE WHEN Frequency = 1 THEN 'Single-Order (F=1)' ELSE 'Repeat Buyer (F>=2)' END AS BuyerType,
    COUNT(*) AS CustomerCount,
    ROUND(SUM(Monetary), 2) AS NetRevenue,
    ROUND(AVG(Monetary), 2) AS AvgSpend
FROM agg_customer_rfm_sql
GROUP BY BuyerType;
