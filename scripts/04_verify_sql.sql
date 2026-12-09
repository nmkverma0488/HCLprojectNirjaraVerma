-- Phase 2 - Step 2: Verification SQL Queries
-- Standard ANSI SQL compatible with both DuckDB (against read_csv_auto('data/clean_with_dupes.csv'))
-- and SQLite (when loaded into table `bookings`).
-- Executed locally via scripts/04_run_sql_verify.py.

-- QUERY: verify_by_month
SELECT
    arrival_month_num,
    arrival_date_month,
    COUNT(*) AS total_bookings,
    SUM(is_canceled) AS canceled_bookings,
    ROUND(SUM(is_canceled) * 100.0 / COUNT(*), 4) AS cancel_rate_pct,
    ROUND(AVG(adr), 2) AS avg_adr,
    ROUND(SUM(CASE WHEN is_canceled = 1 THEN adr * total_nights ELSE 0 END), 2) AS lost_revenue
FROM bookings
GROUP BY arrival_month_num, arrival_date_month
ORDER BY arrival_month_num;

-- QUERY: verify_by_year_month
SELECT
    arrival_year_month,
    COUNT(*) AS total_bookings,
    SUM(is_canceled) AS canceled_bookings,
    ROUND(SUM(is_canceled) * 100.0 / COUNT(*), 4) AS cancel_rate_pct,
    ROUND(AVG(adr), 2) AS avg_adr,
    ROUND(SUM(CASE WHEN is_canceled = 1 THEN adr * total_nights ELSE 0 END), 2) AS lost_revenue
FROM bookings
GROUP BY arrival_year_month
ORDER BY arrival_year_month;

-- QUERY: verify_by_channel_segment
SELECT
    distribution_channel,
    market_segment,
    COUNT(*) AS total_bookings,
    SUM(is_canceled) AS canceled_bookings,
    ROUND(SUM(is_canceled) * 100.0 / COUNT(*), 4) AS cancel_rate_pct,
    ROUND(AVG(adr), 2) AS avg_adr,
    ROUND(SUM(CASE WHEN is_canceled = 1 THEN adr * total_nights ELSE 0 END), 2) AS lost_revenue
FROM bookings
GROUP BY distribution_channel, market_segment
ORDER BY total_bookings DESC, distribution_channel ASC, market_segment ASC;

-- QUERY: verify_by_lead_bucket
SELECT
    lead_time_bucket,
    COUNT(*) AS total_bookings,
    SUM(is_canceled) AS canceled_bookings,
    ROUND(SUM(is_canceled) * 100.0 / COUNT(*), 4) AS cancel_rate_pct,
    ROUND(AVG(adr), 2) AS avg_adr,
    ROUND(SUM(CASE WHEN is_canceled = 1 THEN adr * total_nights ELSE 0 END), 2) AS lost_revenue
FROM bookings
GROUP BY lead_time_bucket
ORDER BY
    CASE lead_time_bucket
        WHEN '0-7' THEN 1
        WHEN '8-30' THEN 2
        WHEN '31-90' THEN 3
        WHEN '91-180' THEN 4
        WHEN '181-365' THEN 5
        WHEN '365+' THEN 6
        ELSE 99
    END;
