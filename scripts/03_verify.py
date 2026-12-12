"""
Phase 2 - Step 1: Pandas Cancellation Rate Verification
Computes cancellation rates on the primary dashboard dataset (data/clean_with_dupes.csv)
across 4 required groupings and saves CSVs to outputs/.
"""

from __future__ import annotations

from pathlib import Path
import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "clean" / "clean_with_dupes.csv"
OUTPUTS_DIR = ROOT / "outputs"

LEAD_BUCKET_ORDER = {
    "0-7": 1,
    "8-30": 2,
    "31-90": 3,
    "91-180": 4,
    "181-365": 5,
    "365+": 6,
}


def summarize(df: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    """Aggregate booking counts, cancellations, cancel rate (%), ADR, and lost revenue."""
    work = df.copy()
    work["canceled_revenue_loss"] = work["is_canceled"] * work["adr"] * work["total_nights"]
    agg = (
        work.groupby(group_cols, as_index=False)
        .agg(
            total_bookings=("booking_id", "count"),
            canceled_bookings=("is_canceled", "sum"),
            avg_adr=("adr", "mean"),
            lost_revenue=("canceled_revenue_loss", "sum"),
        )
    )
    agg["cancel_rate_pct"] = (
        agg["canceled_bookings"] * 100.0 / agg["total_bookings"]
    ).round(4)
    agg["avg_adr"] = agg["avg_adr"].round(2)
    agg["lost_revenue"] = agg["lost_revenue"].round(2)
    # Reorder columns cleanly
    metric_cols = [
        "total_bookings",
        "canceled_bookings",
        "cancel_rate_pct",
        "avg_adr",
        "lost_revenue",
    ]
    return agg[group_cols + metric_cols]


def main() -> None:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(DATA_PATH)

    # 1. By arrival month (Jan -> Dec)
    by_month = (
        summarize(df, ["arrival_month_num", "arrival_date_month"])
        .sort_values("arrival_month_num")
        .reset_index(drop=True)
    )
    by_month.to_csv(OUTPUTS_DIR / "verify_by_month.csv", index=False)

    # 2. By arrival year-month (chronological)
    by_ym = (
        summarize(df, ["arrival_year_month"])
        .sort_values("arrival_year_month")
        .reset_index(drop=True)
    )
    by_ym.to_csv(OUTPUTS_DIR / "verify_by_year_month.csv", index=False)

    # 3. By distribution_channel and market_segment
    by_ch = (
        summarize(df, ["distribution_channel", "market_segment"])
        .sort_values(
            ["total_bookings", "distribution_channel", "market_segment"],
            ascending=[False, True, True],
        )
        .reset_index(drop=True)
    )
    by_ch.to_csv(OUTPUTS_DIR / "verify_by_channel_segment.csv", index=False)

    # 4. By lead_time_bucket
    by_lead = summarize(df, ["lead_time_bucket"])
    by_lead["_ord"] = by_lead["lead_time_bucket"].map(LEAD_BUCKET_ORDER)
    by_lead = by_lead.sort_values("_ord").drop(columns=["_ord"]).reset_index(drop=True)
    by_lead.to_csv(OUTPUTS_DIR / "verify_by_lead_bucket.csv", index=False)

    print("=== PANDAS: BY ARRIVAL MONTH ===")
    print(by_month.to_string(index=False))
    print("\nSaved 4 verification CSVs to outputs/.")


if __name__ == "__main__":
    main()
