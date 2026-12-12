"""
Phase 1 - Step 1: Data Profiling Script
Profiles the raw Hotel Booking Demand dataset without modifying rows.
Outputs:
  - outputs/profile_overview.json
  - outputs/profile_columns.csv
  - outputs/profile_value_counts.txt
"""

from __future__ import annotations

import json
from pathlib import Path
import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
OUTPUTS_DIR = ROOT / "outputs"


def resolve_input_csv() -> Path:
    """Resolve input CSV path in data/raw/ or data/."""
    for rel in (
        Path("data/raw/hotel_bookings.csv"),
        Path("data/raw/hotel_booking.csv"),
        Path("data/hotel_bookings.csv"),
        Path("data/hotel_booking.csv"),
    ):
        candidate = ROOT / rel
        if candidate.exists():
            return candidate
    raise FileNotFoundError(
        "Neither data/raw/hotel_bookings.csv nor data/raw/hotel_booking.csv was found."
    )


def main() -> None:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    input_path = resolve_input_csv()
    df = pd.read_csv(input_path)

    n_rows, n_cols = df.shape
    exact_dupes = int(df.duplicated(keep="first").sum())
    exact_dupes_all = int(df.duplicated(keep=False).sum())

    # Column-level profile
    col_records = []
    for col in df.columns:
        s = df[col]
        null_cnt = int(s.isna().sum())
        col_records.append(
            {
                "column": col,
                "dtype": str(s.dtype),
                "non_null_count": int(s.notna().sum()),
                "null_count": null_cnt,
                "null_pct": round(null_cnt / n_rows * 100, 4),
                "n_unique": int(s.nunique(dropna=True)),
                "sample_values": ", ".join(map(str, s.dropna().unique()[:5])),
            }
        )
    col_df = pd.DataFrame(col_records)
    col_df.to_csv(OUTPUTS_DIR / "profile_columns.csv", index=False)

    # Anomaly counts (read-only checks)
    total_nights = df["stays_in_weekend_nights"] + df["stays_in_week_nights"]
    zero_nights_mask = total_nights == 0
    children_filled = df["children"].fillna(0)
    total_guests = df["adults"] + children_filled + df["babies"]
    zero_guests_mask = total_guests == 0

    overview = {
        "input_file": str(input_path.relative_to(ROOT)),
        "rows": n_rows,
        "columns": n_cols,
        "exact_duplicate_rows_extra": exact_dupes,
        "exact_duplicate_rows_involved": exact_dupes_all,
        "overall_cancel_rate_raw": round(float(df["is_canceled"].mean()), 6),
        "total_canceled_raw": int(df["is_canceled"].sum()),
        "zero_night_rows": int(zero_nights_mask.sum()),
        "zero_night_canceled": int(df.loc[zero_nights_mask, "is_canceled"].sum()),
        "zero_night_no_show": int(
            (df.loc[zero_nights_mask, "reservation_status"] == "No-Show").sum()
        ),
        "zero_guest_rows": int(zero_guests_mask.sum()),
        "missing_country_rows": int(df["country"].isna().sum()),
        "missing_children_rows": int(df["children"].isna().sum()),
        "missing_agent_rows": int(df["agent"].isna().sum()),
        "missing_company_rows": int(df["company"].isna().sum()),
        "meal_undefined_rows": int((df["meal"] == "Undefined").sum()),
        "market_segment_undefined_rows": int((df["market_segment"] == "Undefined").sum()),
        "distribution_channel_undefined_rows": int(
            (df["distribution_channel"] == "Undefined").sum()
        ),
        "adr_negative_rows": int((df["adr"] < 0).sum()),
        "adr_zero_rows": int((df["adr"] == 0).sum()),
        "adr_gt_1000_rows": int((df["adr"] > 1000).sum()),
        "adr_min": float(df["adr"].min()),
        "adr_max": float(df["adr"].max()),
        "adr_mean": round(float(df["adr"].mean()), 4),
        "adr_median": float(df["adr"].median()),
        "year_min": int(df["arrival_date_year"].min()),
        "year_max": int(df["arrival_date_year"].max()),
    }

    with open(OUTPUTS_DIR / "profile_overview.json", "w", encoding="utf-8") as f:
        json.dump(overview, f, indent=2)

    # Value counts for key categoricals
    cat_cols = [
        "hotel",
        "is_canceled",
        "arrival_date_year",
        "arrival_date_month",
        "meal",
        "market_segment",
        "distribution_channel",
        "deposit_type",
        "customer_type",
        "reservation_status",
        "is_repeated_guest",
    ]
    lines = [
        f"Dataset: {overview['input_file']}",
        f"Shape: {n_rows} rows x {n_cols} columns",
        f"Exact duplicates (keep='first'): {exact_dupes}",
        "",
    ]
    for col in cat_cols:
        lines.append(f"=== {col} ===")
        vc = df[col].value_counts(dropna=False)
        for k, v in vc.items():
            lines.append(f"  {k}: {v} ({v / n_rows * 100:.2f}%)")
        lines.append("")

    # Numeric summary
    lines.append("=== Numeric Summary ===")
    lines.append(df.describe(include="number").T.to_string())

    (OUTPUTS_DIR / "profile_value_counts.txt").write_text(
        "\n".join(lines), encoding="utf-8"
    )

    print(json.dumps(overview, indent=2))


if __name__ == "__main__":
    main()
