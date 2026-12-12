"""
Phase 6: KPI Computation, High-Risk Profile Extraction, and Publication Charts
Reads data/clean_with_dupes.csv (and clean_no_dupes.csv for sensitivity),
exports structured KPI/driver tables to outputs/, and saves 3 PNG charts to outputs/.
"""

from __future__ import annotations

import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
DATA_WITH_DUPES = ROOT / "data" / "clean" / "clean_with_dupes.csv"
DATA_NO_DUPES = ROOT / "data" / "clean" / "clean_no_dupes.csv"
OUTPUTS_DIR = ROOT / "outputs"

LEAD_ORDER = ["0-7", "8-30", "31-90", "91-180", "181-365", "365+"]


def compute_kpis(df: pd.DataFrame) -> dict:
    """Compute core portfolio KPIs strictly from the dataframe."""
    canceled_mask = df["is_canceled"] == 1
    realized_mask = df["is_canceled"] == 0
    hr_mask = df["high_risk_flag"] == 1

    total_bookings = int(len(df))
    canceled_bookings = int(canceled_mask.sum())
    realized_bookings = int(realized_mask.sum())
    lost_rev = float((df.loc[canceled_mask, "adr"] * df.loc[canceled_mask, "total_nights"]).sum())
    realized_rev = float((df.loc[realized_mask, "adr"] * df.loc[realized_mask, "total_nights"]).sum())
    non_refund_cnt = int((df["deposit_type"] == "Non Refund").sum())
    repeat_cnt = int((df["is_repeated_guest"] == 1).sum())
    hr_cnt = int(hr_mask.sum())
    hr_canceled = int(df.loc[hr_mask, "is_canceled"].sum())
    non_hr_canceled = int(df.loc[~hr_mask, "is_canceled"].sum())

    return {
        "total_bookings": total_bookings,
        "canceled_bookings": canceled_bookings,
        "realized_bookings": realized_bookings,
        "cancellation_rate_pct": round(canceled_bookings * 100.0 / total_bookings, 4),
        "adr_mean": round(float(df["adr"].mean()), 2),
        "adr_median": round(float(df["adr"].median()), 2),
        "adr_raw_mean": round(float(df["adr_raw"].mean()), 2),
        "lost_revenue_cancellations": round(lost_rev, 2),
        "realized_revenue": round(realized_rev, 2),
        "non_refundable_deposit_count": non_refund_cnt,
        "non_refundable_deposit_share_pct": round(non_refund_cnt * 100.0 / total_bookings, 4),
        "avg_lead_time_days": round(float(df["lead_time"].mean()), 2),
        "median_lead_time_days": round(float(df["lead_time"].median()), 2),
        "repeat_guest_count": repeat_cnt,
        "repeat_guest_share_pct": round(repeat_cnt * 100.0 / total_bookings, 4),
        "high_risk_bookings": hr_cnt,
        "high_risk_share_pct": round(hr_cnt * 100.0 / total_bookings, 4),
        "high_risk_canceled": hr_canceled,
        "high_risk_cancel_rate_pct": round(hr_canceled * 100.0 / hr_cnt, 4),
        "high_risk_share_of_all_cancellations_pct": round(hr_canceled * 100.0 / canceled_bookings, 4),
        "high_risk_lost_revenue": round(
            float((df.loc[hr_mask & canceled_mask, "adr"] * df.loc[hr_mask & canceled_mask, "total_nights"]).sum()),
            2,
        ),
        "standard_risk_bookings": total_bookings - hr_cnt,
        "standard_risk_cancel_rate_pct": round(non_hr_canceled * 100.0 / (total_bookings - hr_cnt), 4),
    }


def group_stats(df: pd.DataFrame, col: str) -> pd.DataFrame:
    work = df.copy()
    work["lost_rev"] = work["is_canceled"] * work["adr"] * work["total_nights"]
    g = (
        work.groupby(col, as_index=False)
        .agg(
            total_bookings=("booking_id", "count"),
            canceled_bookings=("is_canceled", "sum"),
            avg_adr=("adr", "mean"),
            avg_lead_time=("lead_time", "mean"),
            lost_revenue=("lost_rev", "sum"),
        )
    )
    g["cancel_rate_pct"] = (g["canceled_bookings"] * 100.0 / g["total_bookings"]).round(4)
    g["share_of_bookings_pct"] = (g["total_bookings"] * 100.0 / len(df)).round(2)
    g["avg_adr"] = g["avg_adr"].round(2)
    g["avg_lead_time"] = g["avg_lead_time"].round(2)
    g["lost_revenue"] = g["lost_revenue"].round(2)
    return g


def save_chart_monthly(df: pd.DataFrame) -> None:
    """Chart 1: Monthly Arrival Volume & Cancellation Rate by Hotel."""
    month_hotel = (
        df.groupby(["arrival_month_num", "arrival_date_month", "hotel"], as_index=False)
        .agg(total=("booking_id", "count"), canceled=("is_canceled", "sum"))
    )
    month_hotel["cancel_rate"] = month_hotel["canceled"] * 100.0 / month_hotel["total"]

    month_all = (
        df.groupby(["arrival_month_num", "arrival_date_month"], as_index=False)
        .agg(total=("booking_id", "count"), canceled=("is_canceled", "sum"))
        .sort_values("arrival_month_num")
    )
    month_all["short"] = month_all["arrival_date_month"].str[:3]
    month_all["cancel_rate"] = month_all["canceled"] * 100.0 / month_all["total"]

    city = month_hotel[month_hotel["hotel"] == "City Hotel"].sort_values("arrival_month_num")
    resort = month_hotel[month_hotel["hotel"] == "Resort Hotel"].sort_values("arrival_month_num")

    fig, ax1 = plt.subplots(figsize=(11, 5.5), dpi=160)
    x = np.arange(len(month_all))
    ax1.bar(x, month_all["total"], color="#DCE6F1", edgecolor="#95B3D7", label="Total Bookings (All Hotels)")
    ax1.set_ylabel("Total Arrival Bookings", color="#2F5597", fontsize=10, fontweight="bold")
    ax1.tick_params(axis="y", labelcolor="#2F5597")
    ax1.yaxis.set_major_formatter(mtick.StrMethodFormatter("{x:,.0f}"))
    ax1.set_xticks(x)
    ax1.set_xticklabels(month_all["short"], fontsize=10)
    ax1.set_xlabel("Arrival Month (July 2015 – August 2017 Combined)", fontsize=10)

    ax2 = ax1.twinx()
    ax2.plot(x, city["cancel_rate"].values, marker="o", linewidth=2.3, color="#C00000", label="City Hotel Cancel Rate (%)")
    ax2.plot(x, resort["cancel_rate"].values, marker="s", linewidth=2.3, color="#2E75B6", label="Resort Hotel Cancel Rate (%)")
    ax2.axhline(df["is_canceled"].mean() * 100, color="#595959", linestyle="--", linewidth=1.2, label="Overall Baseline (37.04%)")
    ax2.set_ylabel("Cancellation Rate (%)", color="#C00000", fontsize=10, fontweight="bold")
    ax2.set_ylim(0, 55)
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left", frameon=True, fontsize=8.5, ncol=2)

    plt.title("Arrival-Month Booking Volume & Cancellation Rate by Hotel", fontsize=13, fontweight="bold", pad=12)
    fig.tight_layout()
    fig.savefig(OUTPUTS_DIR / "chart_monthly_cancellation.png")
    plt.close(fig)


def save_chart_lead_deposit(df: pd.DataFrame) -> None:
    """Chart 2: Cancellation Rate by Lead-Time Bucket & Deposit Type."""
    lead_df = group_stats(df, "lead_time_bucket")
    lead_df["ord"] = lead_df["lead_time_bucket"].map({b: i for i, b in enumerate(LEAD_ORDER)})
    lead_df = lead_df.sort_values("ord")

    dep_df = group_stats(df, "deposit_type").sort_values("cancel_rate_pct", ascending=True)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5), dpi=160)

    bars1 = ax1.bar(lead_df["lead_time_bucket"], lead_df["cancel_rate_pct"], color="#2F5597", width=0.6)
    ax1.axhline(df["is_canceled"].mean() * 100, color="#C00000", linestyle="--", linewidth=1.2, label="Overall (37.04%)")
    ax1.set_title("Cancellation Rate by Lead-Time Bucket", fontsize=11.5, fontweight="bold")
    ax1.set_xlabel("Lead Time (Days Before Arrival)", fontsize=9.5)
    ax1.set_ylabel("Cancellation Rate (%)", fontsize=9.5)
    ax1.set_ylim(0, 80)
    ax1.legend(loc="upper left", fontsize=8.5)
    for b, cnt in zip(bars1, lead_df["total_bookings"]):
        h = b.get_height()
        ax1.text(b.get_x() + b.get_width() / 2, h + 1.5, f"{h:.1f}%\n(n={cnt:,})", ha="center", va="bottom", fontsize=7.8)

    colors2 = ["#70AD47" if r < 30 else ("#ED7D31" if r < 60 else "#C00000") for r in dep_df["cancel_rate_pct"]]
    bars2 = ax2.barh(dep_df["deposit_type"], dep_df["cancel_rate_pct"], color=colors2, height=0.5)
    ax2.set_title("Cancellation Rate by Deposit Policy", fontsize=11.5, fontweight="bold")
    ax2.set_xlabel("Cancellation Rate (%)", fontsize=9.5)
    ax2.set_xlim(0, 148)
    for b, cnt in zip(bars2, dep_df["total_bookings"]):
        w = b.get_width()
        ax2.text(w + 1.5, b.get_y() + b.get_height() / 2, f"{w:.2f}% (n={cnt:,})", va="center", ha="left", fontsize=8.5)

    fig.suptitle("Lead Time & Deposit Type Are the Strongest Cancellation Predictors", fontsize=13, fontweight="bold", y=1.01)
    fig.tight_layout()
    fig.savefig(OUTPUTS_DIR / "chart_lead_time_deposit.png", bbox_inches="tight")
    plt.close(fig)


def save_chart_high_risk(df: pd.DataFrame) -> None:
    """Chart 3: High-Risk Profile vs. Overall Baseline & Key Risk Segments."""
    overall_rate = df["is_canceled"].mean() * 100
    segments = [
        ("Standard Risk Tier\n(high_risk_flag = 0)", df[df["high_risk_flag"] == 0]),
        ("Overall Baseline\n(All 119,390 Bookings)", df),
        ("Portugal Domestic\n(country = PRT)", df[df["country"] == "PRT"]),
        ("Market Segment:\nGroups", df[df["market_segment"] == "Groups"]),
        ("Transient + TA/TO\n+ Lead > 90d + 0 Req", df[(df["lead_time"] > 90) & (df["total_of_special_requests"] == 0) & (df["distribution_channel"] == "TA/TO") & (df["customer_type"] == "Transient")]),
        ("Combined High-Risk\n(high_risk_flag = 1)", df[df["high_risk_flag"] == 1]),
        ("Prior Cancellations\n(> 0)", df[df["previous_cancellations"] > 0]),
        ("Deposit Type:\nNon Refund", df[df["deposit_type"] == "Non Refund"]),
    ]

    labels, rates, counts = [], [], []
    for label, sub in segments:
        labels.append(label)
        rates.append(sub["is_canceled"].mean() * 100)
        counts.append(len(sub))

    fig, ax = plt.subplots(figsize=(10.5, 5.5), dpi=160)
    y = np.arange(len(labels))
    colors = ["#4472C4" if "Standard" in l else ("#7F7F7F" if "Overall" in l else ("#9E0B0F" if "Combined" in l else "#D9534F")) for l in labels]
    bars = ax.barh(y, rates, color=colors, height=0.62)
    ax.axvline(overall_rate, color="#333333", linestyle="--", linewidth=1.3, label=f"Overall Baseline ({overall_rate:.2f}%)")
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=9)
    ax.set_xlabel("Cancellation Rate (%)", fontsize=10, fontweight="bold")
    ax.set_xlim(0, 118)
    ax.set_title("High-Risk Booking Profile vs. Overall Cancellation Rate (Leakage-Free)", fontsize=12.5, fontweight="bold", pad=10)
    ax.legend(loc="lower right", fontsize=9)

    for b, cnt in zip(bars, counts):
        w = b.get_width()
        ax.text(w + 1.2, b.get_y() + b.get_height() / 2, f"{w:.2f}%  (n={cnt:,})", va="center", ha="left", fontsize=8.5)

    fig.tight_layout()
    fig.savefig(OUTPUTS_DIR / "chart_high_risk_profile.png")
    plt.close(fig)


def main() -> None:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(DATA_WITH_DUPES)
    df_nodup = pd.read_csv(DATA_NO_DUPES)

    kpis_all = compute_kpis(df)
    kpis_nodup = compute_kpis(df_nodup)

    # Breakdowns
    by_hotel = group_stats(df, "hotel").sort_values("total_bookings", ascending=False)
    by_deposit = group_stats(df, "deposit_type").sort_values("cancel_rate_pct", ascending=False)
    by_cust = group_stats(df, "customer_type").sort_values("cancel_rate_pct", ascending=False)
    by_country = group_stats(df, "country").sort_values("total_bookings", ascending=False)
    by_ms = group_stats(df, "market_segment").sort_values("total_bookings", ascending=False)
    by_dc = group_stats(df, "distribution_channel").sort_values("total_bookings", ascending=False)
    by_req = group_stats(df, "total_of_special_requests").sort_values("total_of_special_requests")
    by_room_chg = group_stats(df, "room_changed")
    by_family = group_stats(df, "is_family")
    by_repeat = group_stats(df, "is_repeated_guest")

    df["has_prev_cancel"] = (df["previous_cancellations"] > 0).astype(int)
    by_prev_cancel = group_stats(df, "has_prev_cancel")

    df["is_prt"] = (df["country"] == "PRT").astype(int)
    by_prt = group_stats(df, "is_prt")

    by_hotel.to_csv(OUTPUTS_DIR / "kpi_by_hotel.csv", index=False)
    by_deposit.to_csv(OUTPUTS_DIR / "kpi_by_deposit.csv", index=False)
    by_cust.to_csv(OUTPUTS_DIR / "kpi_by_customer_type.csv", index=False)
    by_ms.to_csv(OUTPUTS_DIR / "kpi_by_market_segment.csv", index=False)
    by_dc.to_csv(OUTPUTS_DIR / "kpi_by_distribution_channel.csv", index=False)
    by_req.to_csv(OUTPUTS_DIR / "kpi_by_special_requests.csv", index=False)
    by_country.head(15).to_csv(OUTPUTS_DIR / "top_15_countries.csv", index=False)

    drivers = {
        "kpis_with_dupes": kpis_all,
        "kpis_no_dupes": kpis_nodup,
        "by_hotel": by_hotel.to_dict(orient="records"),
        "by_deposit_type": by_deposit.to_dict(orient="records"),
        "by_customer_type": by_cust.to_dict(orient="records"),
        "by_prev_cancel": by_prev_cancel.to_dict(orient="records"),
        "by_prt_vs_intl": by_prt.to_dict(orient="records"),
        "by_room_changed": by_room_chg.to_dict(orient="records"),
        "by_family": by_family.to_dict(orient="records"),
        "by_repeated_guest": by_repeat.to_dict(orient="records"),
    }
    with open(OUTPUTS_DIR / "kpis_summary.json", "w", encoding="utf-8") as f:
        json.dump(drivers, f, indent=2)

    # Save 3 PNG charts
    save_chart_monthly(df)
    save_chart_lead_deposit(df)
    save_chart_high_risk(df)

    print("=== KPI SUMMARY (clean_with_dupes.csv) ===")
    print(json.dumps(kpis_all, indent=2))
    print("\nSaved charts and KPI JSON/CSVs to outputs/.")


if __name__ == "__main__":
    main()
