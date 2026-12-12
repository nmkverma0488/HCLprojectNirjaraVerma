"""
Phase 3: Star Schema Builder
Builds normalized dimension tables and fact_bookings from data/clean_with_dupes.csv
and exports one CSV per table to data/star/.
Verifies referential integrity across all foreign keys.
"""

from __future__ import annotations

import json
from pathlib import Path
import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "clean" / "clean_with_dupes.csv"
STAR_DIR = ROOT / "data" / "star"
OUTPUTS_DIR = ROOT / "outputs"


def build_dim(
    df: pd.DataFrame, cols: list[str], key_name: str, sort_cols: list[str] | None = None
) -> pd.DataFrame:
    """Create a deterministic dimension table with a 1-based surrogate key."""
    dim = df[cols].drop_duplicates().copy()
    dim = dim.sort_values(sort_cols or cols).reset_index(drop=True)
    dim.insert(0, key_name, range(1, len(dim) + 1))
    return dim


def main() -> None:
    STAR_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(DATA_PATH)
    n_source = len(df)

    # 1. dim_date (date_key YYYYMMDD integer PK for clean Power BI & Oracle joins)
    dt = pd.to_datetime(df["arrival_date"])
    date_frame = pd.DataFrame(
        {
            "date_key": dt.dt.strftime("%Y%m%d").astype(int),
            "full_date": df["arrival_date"],
            "year": df["arrival_date_year"],
            "quarter": dt.dt.quarter,
            "quarter_label": "Q" + dt.dt.quarter.astype(str),
            "month_num": df["arrival_month_num"],
            "month_name": df["arrival_date_month"],
            "month_short": dt.dt.strftime("%b"),
            "year_month": df["arrival_year_month"],
            "week_number": df["arrival_date_week_number"],
            "day_of_month": df["arrival_date_day_of_month"],
            "day_of_week_num": dt.dt.day_of_week + 1,  # 1=Mon .. 7=Sun
            "day_name": dt.dt.day_name(),
            "is_weekend": (dt.dt.day_of_week >= 5).astype(int),
        }
    ).drop_duplicates(subset=["date_key"]).sort_values("date_key").reset_index(drop=True)
    df["date_key"] = dt.dt.strftime("%Y%m%d").astype(int)

    # 2. dim_hotel
    dim_hotel = build_dim(df, ["hotel"], "hotel_key")
    dim_hotel["hotel_type_code"] = dim_hotel["hotel"].map(
        {"City Hotel": "CITY", "Resort Hotel": "RESORT"}
    )
    df = df.merge(dim_hotel[["hotel_key", "hotel"]], on="hotel", how="left")

    # 3. dim_customer_type
    dim_customer_type = build_dim(df, ["customer_type"], "customer_type_key")
    df = df.merge(
        dim_customer_type[["customer_type_key", "customer_type"]],
        on="customer_type",
        how="left",
    )

    # 4. dim_channel (market_segment + distribution_channel)
    dim_channel = build_dim(
        df, ["market_segment", "distribution_channel"], "channel_key"
    )
    df = df.merge(
        dim_channel, on=["market_segment", "distribution_channel"], how="left"
    )

    # 5. dim_country
    dim_country = build_dim(df, ["country"], "country_key")
    dim_country["is_domestic_prt"] = (dim_country["country"] == "PRT").astype(int)
    df = df.merge(dim_country[["country_key", "country"]], on="country", how="left")

    # 6. dim_room (reserved_room_type, assigned_room_type, room_changed)
    dim_room = build_dim(
        df, ["reserved_room_type", "assigned_room_type", "room_changed"], "room_key"
    )
    df = df.merge(
        dim_room,
        on=["reserved_room_type", "assigned_room_type", "room_changed"],
        how="left",
    )

    # 7. dim_deposit_meal (deposit_type, meal)
    dim_deposit_meal = build_dim(df, ["deposit_type", "meal"], "deposit_meal_key")
    df = df.merge(dim_deposit_meal, on=["deposit_type", "meal"], how="left")

    # 8. fact_bookings (leakage columns reservation_status* kept ONLY out of risk logic;
    # excluded from fact_bookings to enforce clean analytical modeling, or keep is_canceled only)
    fact_cols = [
        "booking_id",
        "date_key",
        "hotel_key",
        "customer_type_key",
        "channel_key",
        "country_key",
        "room_key",
        "deposit_meal_key",
        "is_canceled",
        "lead_time",
        "lead_time_bucket",
        "stays_in_weekend_nights",
        "stays_in_week_nights",
        "total_nights",
        "adults",
        "children",
        "babies",
        "total_guests",
        "is_repeated_guest",
        "previous_cancellations",
        "previous_bookings_not_canceled",
        "booking_changes",
        "agent",
        "company",
        "has_agent",
        "has_company",
        "days_in_waiting_list",
        "adr",
        "adr_raw",
        "required_car_parking_spaces",
        "total_of_special_requests",
        "is_family",
        "is_zero_night",
        "is_zero_guest",
        "is_adr_outlier",
        "is_adr_zero",
        "high_risk_flag",
    ]
    fact_bookings = df[fact_cols].copy()
    # Precompute additive lost_revenue_potential column for convenience (also computed in DAX/SQL)
    fact_bookings["lost_revenue"] = (
        fact_bookings["is_canceled"] * fact_bookings["adr"] * fact_bookings["total_nights"]
    ).round(2)

    tables = {
        "dim_date": date_frame,
        "dim_hotel": dim_hotel,
        "dim_customer_type": dim_customer_type,
        "dim_channel": dim_channel,
        "dim_country": dim_country,
        "dim_room": dim_room,
        "dim_deposit_meal": dim_deposit_meal,
        "fact_bookings": fact_bookings,
    }

    # Referential integrity assertions
    assert len(fact_bookings) == n_source, "Fact row count mismatch!"
    fk_checks = [
        ("date_key", date_frame, "date_key"),
        ("hotel_key", dim_hotel, "hotel_key"),
        ("customer_type_key", dim_customer_type, "customer_type_key"),
        ("channel_key", dim_channel, "channel_key"),
        ("country_key", dim_country, "country_key"),
        ("room_key", dim_room, "room_key"),
        ("deposit_meal_key", dim_deposit_meal, "deposit_meal_key"),
    ]
    for fk_col, dim_df, pk_col in fk_checks:
        assert fact_bookings[fk_col].isna().sum() == 0, f"Null FK in {fk_col}"
        assert dim_df[pk_col].is_unique, f"Duplicate PK in {pk_col}"
        unmatched = set(fact_bookings[fk_col].unique()) - set(dim_df[pk_col].unique())
        assert not unmatched, f"Orphan keys in {fk_col}: {unmatched}"

    summary = {}
    for name, tbl in tables.items():
        out_path = STAR_DIR / f"{name}.csv"
        tbl.to_csv(out_path, index=False)
        summary[name] = {"rows": int(len(tbl)), "columns": int(len(tbl.columns))}

    with open(OUTPUTS_DIR / "star_schema_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("=== STAR SCHEMA BUILT & VERIFIED ===")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
