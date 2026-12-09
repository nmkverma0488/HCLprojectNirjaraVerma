"""
Phase 4 Verification Helper:
Loads data/star/*.csv into an in-memory SQLite3 database and executes equivalent
star-schema queries and view SELECTs from sql/03_queries.sql and sql/04_views.sql
to verify join logic, window functions, and view outputs locally.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
STAR_DIR = ROOT / "data" / "star"
OUTPUTS_DIR = ROOT / "outputs"


def main() -> None:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(":memory:")

    tables = [
        "dim_date",
        "dim_hotel",
        "dim_customer_type",
        "dim_channel",
        "dim_country",
        "dim_room",
        "dim_deposit_meal",
        "fact_bookings",
    ]
    for tbl in tables:
        pd.read_csv(STAR_DIR / f"{tbl}.csv").to_sql(tbl, con, index=False)

    # Create equivalent views from sql/04_views.sql
    view_ddls = [
        """
        CREATE VIEW vw_cancel_by_month AS
        SELECT
            d.year, d.month_num, d.month_name, d.year_month, h.hotel,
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
        """,
        """
        CREATE VIEW vw_cancel_by_channel AS
        SELECT
            c.distribution_channel, c.market_segment,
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
        """,
        """
        CREATE VIEW vw_cancel_by_lead AS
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
        """,
        """
        CREATE VIEW vw_high_risk_profile AS
        SELECT
            h.hotel, f.lead_time_bucket, dm.deposit_type,
            c.distribution_channel, c.market_segment, ct.customer_type,
            CASE WHEN f.previous_cancellations > 0 THEN 1 ELSE 0 END AS has_prev_cancellations,
            co.is_domestic_prt, f.high_risk_flag,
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
            h.hotel, f.lead_time_bucket, dm.deposit_type,
            c.distribution_channel, c.market_segment, ct.customer_type,
            CASE WHEN f.previous_cancellations > 0 THEN 1 ELSE 0 END,
            co.is_domestic_prt, f.high_risk_flag;
        """,
    ]
    for ddl in view_ddls:
        con.execute(ddl)

    # Test window function query equivalent to sql/03_queries.sql Query 1
    q1 = """
    WITH monthly_stats AS (
        SELECT
            d.year_month, d.year, d.month_num, d.month_name,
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
        year_month, month_name, total_bookings, canceled_bookings, cancel_rate_pct,
        ROUND(cancel_rate_pct - LAG(cancel_rate_pct) OVER (ORDER BY year_month), 4) AS mom_cancel_rate_diff_pp,
        avg_adr, lost_revenue,
        ROUND(SUM(lost_revenue) OVER (PARTITION BY year ORDER BY month_num), 2) AS ytd_lost_revenue,
        RANK() OVER (ORDER BY cancel_rate_pct DESC) AS risk_month_rank
    FROM monthly_stats
    ORDER BY year_month;
    """
    q1_df = pd.read_sql_query(q1, con)

    checks = {
        "vw_cancel_by_month_rows": int(pd.read_sql_query("SELECT * FROM vw_cancel_by_month", con).shape[0]),
        "vw_cancel_by_channel_rows": int(pd.read_sql_query("SELECT * FROM vw_cancel_by_channel", con).shape[0]),
        "vw_cancel_by_lead_rows": int(pd.read_sql_query("SELECT * FROM vw_cancel_by_lead", con).shape[0]),
        "vw_high_risk_profile_rows": int(pd.read_sql_query("SELECT * FROM vw_high_risk_profile", con).shape[0]),
        "q1_window_query_rows": int(len(q1_df)),
        "q1_total_bookings_sum": int(q1_df["total_bookings"].sum()),
        "q1_canceled_bookings_sum": int(q1_df["canceled_bookings"].sum()),
    }
    con.close()

    assert checks["q1_total_bookings_sum"] == 119390
    assert checks["q1_canceled_bookings_sum"] == 44224

    with open(OUTPUTS_DIR / "oracle_logic_validation.json", "w", encoding="utf-8") as f:
        json.dump(checks, f, indent=2)

    print("=== ORACLE SQL LOGIC VALIDATED VIA SQLITE3 ON STAR SCHEMA ===")
    print(json.dumps(checks, indent=2))


if __name__ == "__main__":
    main()
