-- ============================================================================
-- File: sql/04_views.sql
-- Target RDBMS: Oracle Database 19c / Oracle XE 21c
-- Execution Status: WRITTEN ONLY FOR ORACLE (NOT EXECUTED against Oracle here,
--   as Oracle Database is not installed in this local environment).
-- Logic Validation: Equivalent view SELECT queries were executed and verified
--   locally against data/star/*.csv via scripts/05b_verify_oracle_logic.py.
-- ============================================================================

-- 1. vw_cancel_by_month (Arrival-month seasonality & hotel breakdown)
CREATE OR REPLACE VIEW vw_cancel_by_month AS
SELECT
    d.year,
    d.month_num,
    d.month_name,
    d.year_month,
    h.hotel,
    COUNT(*) AS total_bookings,
    SUM(f.is_canceled) AS canceled_bookings,
    ROUND(SUM(f.is_canceled) * 100.0 / COUNT(*), 4) AS cancel_rate_pct,
    ROUND(AVG(f.adr), 2) AS avg_adr,
    ROUND(AVG(f.lead_time), 2) AS avg_lead_time_days,
    ROUND(SUM(f.lost_revenue), 2) AS lost_revenue
FROM fact_bookings f
JOIN dim_date d  ON f.date_key = d.date_key
JOIN dim_hotel h ON f.hotel_key = h.hotel_key
GROUP BY d.year, d.month_num, d.month_name, d.year_month, h.hotel;

-- 2. vw_cancel_by_channel (Distribution channel & market segment performance)
CREATE OR REPLACE VIEW vw_cancel_by_channel AS
SELECT
    c.distribution_channel,
    c.market_segment,
    COUNT(*) AS total_bookings,
    SUM(f.is_canceled) AS canceled_bookings,
    ROUND(SUM(f.is_canceled) * 100.0 / COUNT(*), 4) AS cancel_rate_pct,
    ROUND(SUM(CASE WHEN dm.deposit_type = 'Non Refund' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS non_refund_share_pct,
    ROUND(AVG(f.adr), 2) AS avg_adr,
    ROUND(AVG(f.lead_time), 2) AS avg_lead_time_days,
    ROUND(SUM(f.lost_revenue), 2) AS lost_revenue
FROM fact_bookings f
JOIN dim_channel c       ON f.channel_key = c.channel_key
JOIN dim_deposit_meal dm ON f.deposit_meal_key = dm.deposit_meal_key
GROUP BY c.distribution_channel, c.market_segment;

-- 3. vw_cancel_by_lead (Lead-time bucket risk & revenue impact)
CREATE OR REPLACE VIEW vw_cancel_by_lead AS
SELECT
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
GROUP BY f.lead_time_bucket;

-- 4. vw_high_risk_profile (Leakage-free high-risk segment breakdown)
CREATE OR REPLACE VIEW vw_high_risk_profile AS
SELECT
    h.hotel,
    f.lead_time_bucket,
    dm.deposit_type,
    c.distribution_channel,
    c.market_segment,
    ct.customer_type,
    CASE WHEN f.previous_cancellations > 0 THEN 1 ELSE 0 END AS has_prev_cancellations,
    co.is_domestic_prt,
    f.high_risk_flag,
    COUNT(*) AS total_bookings,
    SUM(f.is_canceled) AS canceled_bookings,
    ROUND(SUM(f.is_canceled) * 100.0 / COUNT(*), 4) AS cancel_rate_pct,
    ROUND(AVG(f.adr), 2) AS avg_adr,
    ROUND(SUM(f.lost_revenue), 2) AS lost_revenue
FROM fact_bookings f
JOIN dim_hotel h          ON f.hotel_key = h.hotel_key
JOIN dim_deposit_meal dm  ON f.deposit_meal_key = dm.deposit_meal_key
JOIN dim_channel c        ON f.channel_key = c.channel_key
JOIN dim_customer_type ct ON f.customer_type_key = ct.customer_type_key
JOIN dim_country co       ON f.country_key = co.country_key
GROUP BY
    h.hotel,
    f.lead_time_bucket,
    dm.deposit_type,
    c.distribution_channel,
    c.market_segment,
    ct.customer_type,
    CASE WHEN f.previous_cancellations > 0 THEN 1 ELSE 0 END,
    co.is_domestic_prt,
    f.high_risk_flag;
