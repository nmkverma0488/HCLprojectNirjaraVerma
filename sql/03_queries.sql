-- ============================================================================
-- File: sql/03_queries.sql
-- Target RDBMS: Oracle Database 19c / Oracle XE 21c
-- Execution Status: WRITTEN ONLY FOR ORACLE (NOT EXECUTED against Oracle here,
--   as Oracle Database is not installed in this local environment).
-- Logic Validation: Equivalent star-schema queries (including window functions)
--   were executed and verified locally against data/star/*.csv via
--   scripts/05b_verify_oracle_logic.py (SQLite3) and Phase 2 (scripts/04_verify_sql.sql).
-- ============================================================================

-- ----------------------------------------------------------------------------
-- Query 1: Monthly Arrival Cancellation Rate, MoM Delta & Cumulative Lost Revenue
-- Note: "Month" is defined as ARRIVAL month (no booking_date column exists).
-- ----------------------------------------------------------------------------
WITH monthly_stats AS (
    SELECT
        d.year_month,
        d.year,
        d.month_num,
        d.month_name,
        COUNT(*) AS total_bookings,
        SUM(f.is_canceled) AS canceled_bookings,
        ROUND(SUM(f.is_canceled) * 100.0 / COUNT(*), 4) AS cancel_rate_pct,
        ROUND(AVG(f.adr), 2) AS avg_adr,
        ROUND(SUM(f.lost_revenue), 2) AS lost_revenue
    FROM fact_bookings f
    JOIN dim_date d ON f.date_key = d.date_key
    GROUP BY d.year_month, d.year, d.month_num, d.month_name
)
SELECT
    year_month,
    month_name,
    total_bookings,
    canceled_bookings,
    cancel_rate_pct,
    ROUND(
        cancel_rate_pct - LAG(cancel_rate_pct) OVER (ORDER BY year_month),
        4
    ) AS mom_cancel_rate_diff_pp,
    avg_adr,
    lost_revenue,
    ROUND(
        SUM(lost_revenue) OVER (PARTITION BY year ORDER BY month_num),
        2
    ) AS ytd_lost_revenue,
    RANK() OVER (ORDER BY cancel_rate_pct DESC) AS risk_month_rank
FROM monthly_stats
ORDER BY year_month;

-- ----------------------------------------------------------------------------
-- Query 2: Cancellation Rate by Channel & Market Segment with Portfolio Shares
-- ----------------------------------------------------------------------------
SELECT
    c.distribution_channel,
    c.market_segment,
    COUNT(*) AS total_bookings,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS share_of_bookings_pct,
    SUM(f.is_canceled) AS canceled_bookings,
    ROUND(SUM(f.is_canceled) * 100.0 / COUNT(*), 4) AS cancel_rate_pct,
    ROUND(
        SUM(f.is_canceled) * 100.0 / SUM(SUM(f.is_canceled)) OVER (),
        2
    ) AS share_of_cancellations_pct,
    ROUND(SUM(f.lost_revenue), 2) AS lost_revenue,
    DENSE_RANK() OVER (ORDER BY SUM(f.lost_revenue) DESC) AS lost_rev_rank
FROM fact_bookings f
JOIN dim_channel c ON f.channel_key = c.channel_key
GROUP BY c.distribution_channel, c.market_segment
ORDER BY total_bookings DESC, c.distribution_channel, c.market_segment;

-- ----------------------------------------------------------------------------
-- Query 3: Cancellation Rate by Lead-Time Bucket & Hotel with Cumulative Share
-- ----------------------------------------------------------------------------
WITH lead_summary AS (
    SELECT
        h.hotel,
        f.lead_time_bucket,
        CASE f.lead_time_bucket
            WHEN '0-7'     THEN 1
            WHEN '8-30'    THEN 2
            WHEN '31-90'   THEN 3
            WHEN '91-180'  THEN 4
            WHEN '181-365' THEN 5
            WHEN '365+'    THEN 6
            ELSE 99
        END AS bucket_sort,
        COUNT(*) AS total_bookings,
        SUM(f.is_canceled) AS canceled_bookings,
        ROUND(SUM(f.is_canceled) * 100.0 / COUNT(*), 4) AS cancel_rate_pct,
        ROUND(AVG(f.adr), 2) AS avg_adr,
        ROUND(SUM(f.lost_revenue), 2) AS lost_revenue
    FROM fact_bookings f
    JOIN dim_hotel h ON f.hotel_key = h.hotel_key
    GROUP BY h.hotel, f.lead_time_bucket
)
SELECT
    hotel,
    lead_time_bucket,
    total_bookings,
    canceled_bookings,
    cancel_rate_pct,
    ROUND(
        SUM(canceled_bookings) OVER (
            PARTITION BY hotel
            ORDER BY bucket_sort
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) * 100.0 / SUM(canceled_bookings) OVER (PARTITION BY hotel),
        2
    ) AS cum_pct_of_hotel_cancellations,
    avg_adr,
    lost_revenue
FROM lead_summary
ORDER BY hotel, bucket_sort;

-- ----------------------------------------------------------------------------
-- Query 4: High-Risk vs. Non-High-Risk Booking Profile (Leakage-Free)
-- ----------------------------------------------------------------------------
SELECT
    CASE f.high_risk_flag
        WHEN 1 THEN 'High Risk'
        ELSE 'Standard Risk'
    END AS risk_tier,
    COUNT(*) AS total_bookings,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS booking_share_pct,
    SUM(f.is_canceled) AS canceled_bookings,
    ROUND(SUM(f.is_canceled) * 100.0 / COUNT(*), 4) AS cancel_rate_pct,
    ROUND(AVG(f.lead_time), 2) AS avg_lead_time_days,
    ROUND(AVG(f.adr), 2) AS avg_adr,
    ROUND(SUM(f.lost_revenue), 2) AS lost_revenue
FROM fact_bookings f
GROUP BY f.high_risk_flag
ORDER BY f.high_risk_flag DESC;
