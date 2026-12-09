"""
Phase 1 - Step 2: Data Cleaning and Feature Engineering Script
Applies deterministic, leakage-free cleaning rules without silently deleting rows.
Outputs:
  - data/clean_with_dupes.csv (primary dashboard dataset)
  - data/clean_no_dupes.csv   (deduplicated sensitivity dataset)
  - outputs/cleaning_log.csv
  - outputs/phase1_summary.json
"""

from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
OUTPUTS_DIR = ROOT / "outputs"

MONTH_MAP = {
    "January": 1,
    "February": 2,
    "March": 3,
    "April": 4,
    "May": 5,
    "June": 6,
    "July": 7,
    "August": 8,
    "September": 9,
    "October": 10,
    "November": 11,
    "December": 12,
}


def resolve_input_csv() -> Path:
    """Resolve input CSV path, supporting both hotel_bookings.csv and hotel_booking.csv."""
    for name in ("hotel_bookings.csv", "hotel_booking.csv"):
        candidate = DATA_DIR / name
        if candidate.exists():
            return candidate
    raise FileNotFoundError(
        "Neither data/hotel_bookings.csv nor data/hotel_booking.csv was found."
    )


def assign_lead_time_bucket(lead_time: pd.Series) -> pd.Series:
    """Bucket lead_time (days) into 6 ordered bands."""
    bins = [-1, 7, 30, 90, 180, 365, np.inf]
    labels = ["0-7", "8-30", "31-90", "91-180", "181-365", "365+"]
    return pd.cut(lead_time, bins=bins, labels=labels).astype(str)


def main() -> None:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    input_path = resolve_input_csv()
    raw_df = pd.read_csv(input_path)
    n_raw = len(raw_df)

    # Identify exact duplicates on the raw input BEFORE adding surrogate IDs
    exact_dupe_mask = raw_df.duplicated(keep="first")
    n_exact_dupes = int(exact_dupe_mask.sum())

    df = raw_df.copy()
    log_rows: list[dict] = []

    def log_action(
        issue: str,
        column_scope: str,
        rows_affected: int,
        before_state: str,
        after_state: str,
        action_taken: str,
    ) -> None:
        log_rows.append(
            {
                "issue": issue,
                "column_scope": column_scope,
                "rows_affected": int(rows_affected),
                "pct_of_raw": round(rows_affected / n_raw * 100, 4),
                "before_state": before_state,
                "after_state": after_state,
                "action_taken": action_taken,
            }
        )

    # 1. Missing children -> fill 0 and cast to int
    missing_children = int(df["children"].isna().sum())
    df["children"] = df["children"].fillna(0).astype(int)
    log_action(
        issue="Missing children count",
        column_scope="children",
        rows_affected=missing_children,
        before_state=f"{missing_children} nulls (float64)",
        after_state="0 nulls (int64)",
        action_taken="Filled null children with 0 and cast to integer.",
    )

    # 2. Missing country -> fill "Unknown"
    missing_country = int(df["country"].isna().sum())
    df["country"] = df["country"].fillna("Unknown").astype(str).str.strip()
    log_action(
        issue="Missing country ISO code",
        column_scope="country",
        rows_affected=missing_country,
        before_state=f"{missing_country} nulls",
        after_state="0 nulls ('Unknown' assigned)",
        action_taken="Filled missing country values with 'Unknown' to retain rows.",
    )

    # 3. Meal == "Undefined" -> map to "SC" (Self Catering / no meal package)
    meal_undef = int((df["meal"] == "Undefined").sum())
    df["meal"] = df["meal"].replace("Undefined", "SC")
    log_action(
        issue="Meal coded as 'Undefined'",
        column_scope="meal",
        rows_affected=meal_undef,
        before_state=f"{meal_undef} rows with meal='Undefined'",
        after_state="0 rows with 'Undefined' (mapped to 'SC')",
        action_taken="Mapped 'Undefined' to 'SC' (no meal package) per dataset specification.",
    )

    # 4. Null agent and company -> 0 sentinel + binary presence flags
    missing_agent = int(df["agent"].isna().sum())
    missing_company = int(df["company"].isna().sum())
    df["has_agent"] = df["agent"].notna().astype(int)
    df["has_company"] = df["company"].notna().astype(int)
    df["agent"] = df["agent"].fillna(0).astype(int)
    df["company"] = df["company"].fillna(0).astype(int)
    log_action(
        issue="Missing travel agent ID",
        column_scope="agent",
        rows_affected=missing_agent,
        before_state=f"{missing_agent} nulls",
        after_state="0 nulls (0 sentinel + has_agent flag)",
        action_taken="Filled null agent with 0 (No Agent) and created has_agent indicator.",
    )
    log_action(
        issue="Missing corporate company ID",
        column_scope="company",
        rows_affected=missing_company,
        before_state=f"{missing_company} nulls",
        after_state="0 nulls (0 sentinel + has_company flag)",
        action_taken="Filled null company with 0 (No Company) and created has_company indicator.",
    )

    # 5. Zero-night stays -> flag is_zero_night, retain rows
    df["total_nights"] = df["stays_in_weekend_nights"] + df["stays_in_week_nights"]
    df["is_zero_night"] = (df["total_nights"] == 0).astype(int)
    zero_night_mask = df["is_zero_night"] == 1
    zero_night_cnt = int(zero_night_mask.sum())
    zero_night_canceled = int(df.loc[zero_night_mask, "is_canceled"].sum())
    zero_night_noshow = int(
        (df.loc[zero_night_mask, "reservation_status"] == "No-Show").sum()
    )
    log_action(
        issue="Zero-night stays (weekend + week nights == 0)",
        column_scope="stays_in_weekend_nights, stays_in_week_nights",
        rows_affected=zero_night_cnt,
        before_state=f"{zero_night_cnt} rows with total_nights=0 (no flag)",
        after_state=f"{zero_night_cnt} rows retained with is_zero_night=1 ({zero_night_canceled} canceled, {zero_night_noshow} No-Show)",
        action_taken="Retained all zero-night stays and flagged via is_zero_night.",
    )

    # 6. Zero-guest rows -> flag is_zero_guest, retain rows
    df["total_guests"] = df["adults"] + df["children"] + df["babies"]
    df["is_zero_guest"] = (df["total_guests"] == 0).astype(int)
    zero_guest_cnt = int((df["is_zero_guest"] == 1).sum())
    zero_guest_canceled = int(df.loc[df["is_zero_guest"] == 1, "is_canceled"].sum())
    log_action(
        issue="Zero-guest bookings (adults + children + babies == 0)",
        column_scope="adults, children, babies",
        rows_affected=zero_guest_cnt,
        before_state=f"{zero_guest_cnt} rows with total_guests=0",
        after_state=f"{zero_guest_cnt} rows retained with is_zero_guest=1 ({zero_guest_canceled} canceled)",
        action_taken="Retained zero-guest bookings and flagged via is_zero_guest.",
    )

    # 7. Negative or extreme ADR -> preserve adr_raw, flag is_adr_outlier, clean adr
    df["adr_raw"] = df["adr"]
    neg_adr_mask = df["adr_raw"] < 0
    extreme_adr_mask = df["adr_raw"] > 1000
    outlier_adr_mask = neg_adr_mask | extreme_adr_mask
    df["is_adr_outlier"] = outlier_adr_mask.astype(int)
    df["is_adr_zero"] = (df["adr_raw"] == 0).astype(int)

    neg_cnt = int(neg_adr_mask.sum())
    ext_cnt = int(extreme_adr_mask.sum())
    zero_adr_cnt = int((df["adr_raw"] == 0).sum())
    adr_min_before = float(df["adr_raw"].min())
    adr_max_before = float(df["adr_raw"].max())
    adr_mean_before = round(float(df["adr_raw"].mean()), 4)

    # Fix negative ADR -> 0.0
    df.loc[neg_adr_mask, "adr"] = 0.0

    # Fix extreme ADR (> 1000) -> median ADR of matching hotel + reserved_room_type + year + month (excluding outliers)
    valid_adr = df.loc[~outlier_adr_mask]
    group_medians = valid_adr.groupby(
        ["hotel", "reserved_room_type", "arrival_date_year", "arrival_date_month"]
    )["adr"].median()
    for idx in df.index[extreme_adr_mask]:
        key = (
            df.at[idx, "hotel"],
            df.at[idx, "reserved_room_type"],
            df.at[idx, "arrival_date_year"],
            df.at[idx, "arrival_date_month"],
        )
        imputed_val = float(group_medians.get(key, valid_adr["adr"].median()))
        df.at[idx, "adr"] = round(imputed_val, 2)

    adr_min_after = float(df["adr"].min())
    adr_max_after = float(df["adr"].max())
    adr_mean_after = round(float(df["adr"].mean()), 4)

    log_action(
        issue="Negative ADR (< 0)",
        column_scope="adr",
        rows_affected=neg_cnt,
        before_state=f"{neg_cnt} row (min={adr_min_before})",
        after_state=f"0 negative rows (new min={adr_min_after}; adr_raw preserved)",
        action_taken="Floored negative ADR to 0.0 and flagged is_adr_outlier=1.",
    )
    log_action(
        issue="Extreme ADR (> 1000)",
        column_scope="adr",
        rows_affected=ext_cnt,
        before_state=f"{ext_cnt} row (max={adr_max_before}, mean={adr_mean_before})",
        after_state=f"0 rows > 1000 (new max={adr_max_after}, mean={adr_mean_after}; adr_raw preserved)",
        action_taken="Imputed ADR > 1000 using matching hotel/room/month median and flagged is_adr_outlier=1.",
    )
    log_action(
        issue="Zero ADR (== 0)",
        column_scope="adr",
        rows_affected=zero_adr_cnt,
        before_state=f"{zero_adr_cnt} rows with adr=0",
        after_state=f"{zero_adr_cnt} rows retained with is_adr_zero=1",
        action_taken="Retained zero-ADR rows (complementary/zero-night/promo) and flagged is_adr_zero=1.",
    )

    # 8. Undefined market_segment / distribution_channel (keep & log)
    ms_undef = int((df["market_segment"] == "Undefined").sum())
    dc_undef = int((df["distribution_channel"] == "Undefined").sum())
    log_action(
        issue="Undefined market_segment / distribution_channel",
        column_scope="market_segment, distribution_channel",
        rows_affected=dc_undef,
        before_state=f"market_segment Undefined={ms_undef}, distribution_channel Undefined={dc_undef}",
        after_state="Retained as 'Undefined' category",
        action_taken="Retained 'Undefined' segment/channel rows without deletion.",
    )

    # 9. Feature Engineering (strictly leakage-free: reservation_status & reservation_status_date excluded)
    df["arrival_month_num"] = df["arrival_date_month"].map(MONTH_MAP).astype(int)
    arrival_dt = pd.to_datetime(
        dict(
            year=df["arrival_date_year"],
            month=df["arrival_month_num"],
            day=df["arrival_date_day_of_month"],
        ),
        errors="raise",
    )
    df["arrival_date"] = arrival_dt.dt.strftime("%Y-%m-%d")
    df["arrival_year_month"] = arrival_dt.dt.strftime("%Y-%m")
    df["lead_time_bucket"] = assign_lead_time_bucket(df["lead_time"])
    df["is_family"] = ((df["children"] + df["babies"]) > 0).astype(int)
    df["room_changed"] = (
        df["reserved_room_type"] != df["assigned_room_type"]
    ).astype(int)

    # Leakage-free rule-based high_risk_flag (NEVER references reservation_status*)
    df["high_risk_flag"] = (
        (df["deposit_type"] == "Non Refund")
        | (df["previous_cancellations"] > 0)
        | (
            (df["lead_time"] > 90)
            & (df["total_of_special_requests"] == 0)
            & (df["distribution_channel"] == "TA/TO")
            & (df["customer_type"] == "Transient")
        )
    ).astype(int)

    # Add deterministic surrogate row ID for star schema / traceability
    df.insert(0, "booking_id", np.arange(1, len(df) + 1))

    # Build deduplicated version using the exact duplicate mask from raw input
    df_with_dupes = df.copy()
    df_no_dupes = df.loc[~exact_dupe_mask].copy()

    log_action(
        issue="Exact duplicate rows (no booking ID in source)",
        column_scope="all 32 raw columns",
        rows_affected=n_exact_dupes,
        before_state=f"{len(df_with_dupes)} total rows ({n_exact_dupes} exact duplicate rows)",
        after_state=(
            f"clean_with_dupes={len(df_with_dupes)} rows; "
            f"clean_no_dupes={len(df_no_dupes)} rows"
        ),
        action_taken=(
            "Exported both clean_with_dupes.csv (primary dashboard dataset) and "
            "clean_no_dupes.csv (sensitivity dataset)."
        ),
    )

    # Persist outputs
    with_dupes_path = DATA_DIR / "clean_with_dupes.csv"
    no_dupes_path = DATA_DIR / "clean_no_dupes.csv"
    df_with_dupes.to_csv(with_dupes_path, index=False)
    df_no_dupes.to_csv(no_dupes_path, index=False)

    log_df = pd.DataFrame(log_rows)
    log_df.to_csv(OUTPUTS_DIR / "cleaning_log.csv", index=False)

    # Compute summary metrics for Checkpoint 1
    summary = {
        "primary_dashboard_dataset": "data/clean_with_dupes.csv",
        "primary_dataset_rationale": (
            "No booking_id exists in the raw PMS extract; identical rows often represent "
            "valid bulk/group/OTA bookings for the same arrival date and room type. "
            "Removing them drops 26.8% of records and lowers cancellation rate from 37.04% to 27.49%."
        ),
        "with_dupes": {
            "rows": int(len(df_with_dupes)),
            "canceled_rows": int(df_with_dupes["is_canceled"].sum()),
            "cancellation_rate_pct": round(float(df_with_dupes["is_canceled"].mean() * 100), 4),
            "high_risk_rows": int(df_with_dupes["high_risk_flag"].sum()),
            "high_risk_cancel_rate_pct": round(
                float(df_with_dupes.loc[df_with_dupes["high_risk_flag"] == 1, "is_canceled"].mean() * 100),
                4,
            ),
        },
        "no_dupes": {
            "rows": int(len(df_no_dupes)),
            "canceled_rows": int(df_no_dupes["is_canceled"].sum()),
            "cancellation_rate_pct": round(float(df_no_dupes["is_canceled"].mean() * 100), 4),
            "high_risk_rows": int(df_no_dupes["high_risk_flag"].sum()),
            "high_risk_cancel_rate_pct": round(
                float(df_no_dupes.loc[df_no_dupes["high_risk_flag"] == 1, "is_canceled"].mean() * 100),
                4,
            ),
        },
        "zero_night_breakdown": {
            "total": zero_night_cnt,
            "canceled": zero_night_canceled,
            "no_show": zero_night_noshow,
            "checked_out": zero_night_cnt - zero_night_canceled,
        },
    }

    with open(OUTPUTS_DIR / "phase1_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("=== CLEANING LOG ===")
    print(log_df[["issue", "rows_affected", "pct_of_raw", "action_taken"]].to_string(index=False))
    print("\n=== PHASE 1 SUMMARY ===")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
