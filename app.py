"""
Interactive Local Web UI for Hotel Booking and Cancellation Analysis.
Zero extra dependencies required beyond requirements.txt (uses Python stdlib
http.server + pandas + local plotly.min.js bundled inside the plotly package).

Usage:
    python app.py
Then open: http://127.0.0.1:8501
"""

from __future__ import annotations

import argparse
import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pandas as pd
import plotly


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
OUTPUTS_DIR = ROOT / "outputs"
UI_DIR = ROOT / "ui"
PLOTLY_JS_PATH = Path(plotly.__file__).resolve().parent / "package_data" / "plotly.min.js"

LEAD_ORDER = ["0-7", "8-30", "31-90", "91-180", "181-365", "365+"]
MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]


class AnalyticsStore:
    """In-memory store holding cleaned datasets and precomputed audit outputs."""

    def __init__(self) -> None:
        self.datasets = {
            "with_dupes": pd.read_csv(DATA_DIR / "clean" / "clean_with_dupes.csv"),
            "no_dupes": pd.read_csv(DATA_DIR / "clean" / "clean_no_dupes.csv"),
        }
        for df in self.datasets.values():
            df["lost_revenue"] = df["is_canceled"] * df["adr"] * df["total_nights"]
            df["realized_revenue"] = (1 - df["is_canceled"]) * df["adr"] * df["total_nights"]

        self.cleaning_log = pd.read_csv(OUTPUTS_DIR / "cleaning_log.csv").to_dict(orient="records")
        self.verify_by_month = pd.read_csv(OUTPUTS_DIR / "verify_by_month.csv").to_dict(orient="records")
        self.verify_by_lead = pd.read_csv(OUTPUTS_DIR / "verify_by_lead_bucket.csv").to_dict(orient="records")
        self.verify_by_channel = pd.read_csv(OUTPUTS_DIR / "verify_by_channel_segment.csv").to_dict(orient="records")
        self.star_summary = json.loads((OUTPUTS_DIR / "star_schema_summary.json").read_text(encoding="utf-8"))
        self.oracle_validation = json.loads((OUTPUTS_DIR / "oracle_logic_validation.json").read_text(encoding="utf-8"))
        self.kpis_summary = json.loads((OUTPUTS_DIR / "kpis_summary.json").read_text(encoding="utf-8"))

        base = self.datasets["with_dupes"]
        self.filter_options = {
            "hotels": sorted(base["hotel"].unique().tolist()),
            "years": [int(y) for y in sorted(base["arrival_date_year"].unique().tolist())],
            "months": MONTH_NAMES,
            "channels": sorted(base["distribution_channel"].unique().tolist()),
            "deposits": sorted(base["deposit_type"].unique().tolist()),
            "customer_types": sorted(base["customer_type"].unique().tolist()),
        }

    def filter_df(self, params: dict[str, list[str]]) -> pd.DataFrame:
        dataset_key = params.get("dataset", ["with_dupes"])[0]
        df = self.datasets.get(dataset_key, self.datasets["with_dupes"])

        mask = pd.Series(True, index=df.index)
        hotel = params.get("hotel", ["All"])[0]
        if hotel != "All":
            mask &= df["hotel"] == hotel

        year = params.get("year", ["All"])[0]
        if year != "All":
            mask &= df["arrival_date_year"] == int(year)

        month = params.get("month", ["All"])[0]
        if month != "All":
            mask &= df["arrival_date_month"] == month

        channel = params.get("channel", ["All"])[0]
        if channel != "All":
            mask &= df["distribution_channel"] == channel

        deposit = params.get("deposit", ["All"])[0]
        if deposit != "All":
            mask &= df["deposit_type"] == deposit

        risk = params.get("risk", ["All"])[0]
        if risk == "High":
            mask &= df["high_risk_flag"] == 1
        elif risk == "Standard":
            mask &= df["high_risk_flag"] == 0

        return df.loc[mask]

    def dashboard_payload(self, params: dict[str, list[str]]) -> dict:
        sub = self.filter_df(params)
        n = int(len(sub))
        if n == 0:
            return {"empty": True, "kpis": {"total_bookings": 0}}

        canceled = int(sub["is_canceled"].sum())
        non_refund = int((sub["deposit_type"] == "Non Refund").sum())
        repeat_cnt = int((sub["is_repeated_guest"] == 1).sum())
        hr_mask = sub["high_risk_flag"] == 1
        hr_cnt = int(hr_mask.sum())
        hr_canceled = int(sub.loc[hr_mask, "is_canceled"].sum())

        kpis = {
            "total_bookings": n,
            "canceled_bookings": canceled,
            "realized_bookings": n - canceled,
            "cancellation_rate_pct": round(canceled * 100.0 / n, 2),
            "adr_mean": round(float(sub["adr"].mean()), 2),
            "adr_median": round(float(sub["adr"].median()), 2),
            "lost_revenue": round(float(sub["lost_revenue"].sum()), 2),
            "realized_revenue": round(float(sub["realized_revenue"].sum()), 2),
            "non_refundable_share_pct": round(non_refund * 100.0 / n, 2),
            "avg_lead_time_days": round(float(sub["lead_time"].mean()), 2),
            "repeat_guest_share_pct": round(repeat_cnt * 100.0 / n, 2),
            "high_risk_bookings": hr_cnt,
            "high_risk_share_pct": round(hr_cnt * 100.0 / n, 2),
            "high_risk_cancel_rate_pct": round(hr_canceled * 100.0 / hr_cnt, 2) if hr_cnt else 0.0,
        }

        # Monthly aggregation + City/Resort series
        by_month_all = (
            sub.groupby(["arrival_month_num", "arrival_date_month"], as_index=False)
            .agg(
                total_bookings=("booking_id", "count"),
                canceled_bookings=("is_canceled", "sum"),
                avg_adr=("adr", "mean"),
                lost_revenue=("lost_revenue", "sum"),
            )
            .sort_values("arrival_month_num")
        )
        by_month_all["cancel_rate_pct"] = (
            by_month_all["canceled_bookings"] * 100.0 / by_month_all["total_bookings"]
        ).round(2)
        by_month_all["avg_adr"] = by_month_all["avg_adr"].round(2)
        by_month_all["lost_revenue"] = by_month_all["lost_revenue"].round(2)

        by_month_hotel = (
            sub.groupby(["arrival_month_num", "hotel"], as_index=False)
            .agg(total=("booking_id", "count"), canceled=("is_canceled", "sum"))
        )
        by_month_hotel["rate"] = (
            by_month_hotel["canceled"] * 100.0 / by_month_hotel["total"]
        ).round(2)

        city_map = (
            by_month_hotel[by_month_hotel["hotel"] == "City Hotel"]
            .set_index("arrival_month_num")["rate"]
            .to_dict()
        )
        resort_map = (
            by_month_hotel[by_month_hotel["hotel"] == "Resort Hotel"]
            .set_index("arrival_month_num")["rate"]
            .to_dict()
        )
        by_month_records = by_month_all.to_dict(orient="records")
        for r in by_month_records:
            m = r["arrival_month_num"]
            r["city_cancel_rate_pct"] = city_map.get(m)
            r["resort_cancel_rate_pct"] = resort_map.get(m)

        # Year-month trend
        by_ym = (
            sub.groupby("arrival_year_month", as_index=False)
            .agg(
                total_bookings=("booking_id", "count"),
                canceled_bookings=("is_canceled", "sum"),
                lost_revenue=("lost_revenue", "sum"),
            )
            .sort_values("arrival_year_month")
        )
        by_ym["cancel_rate_pct"] = (
            by_ym["canceled_bookings"] * 100.0 / by_ym["total_bookings"]
        ).round(2)
        by_ym["lost_revenue"] = by_ym["lost_revenue"].round(2)

        # Hotel summary
        by_hotel = (
            sub.groupby("hotel", as_index=False)
            .agg(
                total_bookings=("booking_id", "count"),
                canceled_bookings=("is_canceled", "sum"),
                avg_adr=("adr", "mean"),
                lost_revenue=("lost_revenue", "sum"),
            )
        )
        by_hotel["cancel_rate_pct"] = (
            by_hotel["canceled_bookings"] * 100.0 / by_hotel["total_bookings"]
        ).round(2)
        by_hotel["avg_adr"] = by_hotel["avg_adr"].round(2)
        by_hotel["lost_revenue"] = by_hotel["lost_revenue"].round(2)

        # Lead bucket
        by_lead = (
            sub.groupby("lead_time_bucket", as_index=False)
            .agg(
                total_bookings=("booking_id", "count"),
                canceled_bookings=("is_canceled", "sum"),
                lost_revenue=("lost_revenue", "sum"),
            )
        )
        by_lead["ord"] = by_lead["lead_time_bucket"].map({b: i for i, b in enumerate(LEAD_ORDER)})
        by_lead = by_lead.sort_values("ord").drop(columns=["ord"])
        by_lead["cancel_rate_pct"] = (
            by_lead["canceled_bookings"] * 100.0 / by_lead["total_bookings"]
        ).round(2)
        by_lead["lost_revenue"] = by_lead["lost_revenue"].round(2)

        # Deposit type
        by_dep = (
            sub.groupby("deposit_type", as_index=False)
            .agg(
                total_bookings=("booking_id", "count"),
                canceled_bookings=("is_canceled", "sum"),
                lost_revenue=("lost_revenue", "sum"),
            )
            .sort_values("total_bookings", ascending=False)
        )
        by_dep["cancel_rate_pct"] = (
            by_dep["canceled_bookings"] * 100.0 / by_dep["total_bookings"]
        ).round(2)
        by_dep["lost_revenue"] = by_dep["lost_revenue"].round(2)

        # Channel x Market Segment
        by_ch = (
            sub.groupby(["distribution_channel", "market_segment"], as_index=False)
            .agg(
                total_bookings=("booking_id", "count"),
                canceled_bookings=("is_canceled", "sum"),
                avg_adr=("adr", "mean"),
                lost_revenue=("lost_revenue", "sum"),
            )
            .sort_values("total_bookings", ascending=False)
        )
        by_ch["cancel_rate_pct"] = (
            by_ch["canceled_bookings"] * 100.0 / by_ch["total_bookings"]
        ).round(2)
        by_ch["avg_adr"] = by_ch["avg_adr"].round(2)
        by_ch["lost_revenue"] = by_ch["lost_revenue"].round(2)

        # Top 15 countries
        by_country = (
            sub.groupby("country", as_index=False)
            .agg(
                total_bookings=("booking_id", "count"),
                canceled_bookings=("is_canceled", "sum"),
                avg_adr=("adr", "mean"),
                lost_revenue=("lost_revenue", "sum"),
            )
            .sort_values("total_bookings", ascending=False)
            .head(15)
        )
        by_country["cancel_rate_pct"] = (
            by_country["canceled_bookings"] * 100.0 / by_country["total_bookings"]
        ).round(2)
        by_country["avg_adr"] = by_country["avg_adr"].round(2)
        by_country["lost_revenue"] = by_country["lost_revenue"].round(2)

        # Risk cohort comparison
        cohorts = [
            ("Standard Risk (flag = 0)", sub[sub["high_risk_flag"] == 0]),
            ("Filtered Baseline (All)", sub),
            ("Portugal Domestic (PRT)", sub[sub["country"] == "PRT"]),
            ("Segment: Groups", sub[sub["market_segment"] == "Groups"]),
            (
                "Transient + TA/TO + Lead>90 + 0 Req",
                sub[
                    (sub["lead_time"] > 90)
                    & (sub["total_of_special_requests"] == 0)
                    & (sub["distribution_channel"] == "TA/TO")
                    & (sub["customer_type"] == "Transient")
                ],
            ),
            ("Combined High-Risk (flag = 1)", sub[sub["high_risk_flag"] == 1]),
            ("Prior Cancellations (> 0)", sub[sub["previous_cancellations"] > 0]),
            ("Deposit: Non Refund", sub[sub["deposit_type"] == "Non Refund"]),
        ]
        risk_cohorts = []
        for label, cdf in cohorts:
            cnt = int(len(cdf))
            canc = int(cdf["is_canceled"].sum()) if cnt else 0
            risk_cohorts.append(
                {
                    "label": label,
                    "bookings": cnt,
                    "canceled": canc,
                    "cancel_rate_pct": round(canc * 100.0 / cnt, 2) if cnt else 0.0,
                }
            )

        return {
            "empty": False,
            "kpis": kpis,
            "by_month": by_month_records,
            "by_year_month": by_ym.to_dict(orient="records"),
            "by_hotel": by_hotel.to_dict(orient="records"),
            "by_lead_bucket": by_lead.to_dict(orient="records"),
            "by_deposit": by_dep.to_dict(orient="records"),
            "by_channel_segment": by_ch.to_dict(orient="records"),
            "by_country": by_country.to_dict(orient="records"),
            "risk_cohorts": risk_cohorts,
        }

    def evaluate_risk(self, params: dict[str, list[str]]) -> dict:
        """Evaluate leakage-free high_risk_flag and historical segment stats."""
        deposit = params.get("deposit", ["No Deposit"])[0]
        prev_cancel = int(params.get("prev_cancel", ["0"])[0])
        lead_time = int(params.get("lead_time", ["60"])[0])
        channel = params.get("channel", ["TA/TO"])[0]
        customer_type = params.get("customer_type", ["Transient"])[0]
        special_req = int(params.get("special_requests", ["0"])[0])

        triggers = []
        if deposit == "Non Refund":
            triggers.append("Deposit Type is 'Non Refund'")
        if prev_cancel > 0:
            triggers.append("Guest has previous cancellations (> 0)")
        if lead_time > 90 and special_req == 0 and channel == "TA/TO" and customer_type == "Transient":
            triggers.append("Transient + TA/TO + Lead Time > 90 days + 0 Special Requests")

        is_high_risk = len(triggers) > 0

        # Query matching historical bookings on primary dataset (exact match on categoricals + lead bucket)
        df = self.datasets["with_dupes"]
        if lead_time <= 7:
            bucket = "0-7"
        elif lead_time <= 30:
            bucket = "8-30"
        elif lead_time <= 90:
            bucket = "31-90"
        elif lead_time <= 180:
            bucket = "91-180"
        elif lead_time <= 365:
            bucket = "181-365"
        else:
            bucket = "365+"

        cohort = df[
            (df["deposit_type"] == deposit)
            & (df["distribution_channel"] == channel)
            & (df["customer_type"] == customer_type)
            & (df["lead_time_bucket"] == bucket)
            & ((df["previous_cancellations"] > 0) == (prev_cancel > 0))
            & ((df["total_of_special_requests"] == 0) == (special_req == 0))
        ]
        if len(cohort) == 0:
            # Relax special_requests if exact cell is empty
            cohort = df[
                (df["deposit_type"] == deposit)
                & (df["distribution_channel"] == channel)
                & (df["lead_time_bucket"] == bucket)
            ]
            match_scope = f"Relaxed cohort ({deposit}, {channel}, {bucket} days)"
        else:
            match_scope = f"Exact historical cohort ({deposit}, {channel}, {customer_type}, {bucket} days)"

        cnt = int(len(cohort))
        rate = round(float(cohort["is_canceled"].mean() * 100.0), 2) if cnt else None
        return {
            "high_risk_flag": int(is_high_risk),
            "risk_label": "HIGH RISK" if is_high_risk else "STANDARD RISK",
            "triggers": triggers,
            "lead_time_bucket": bucket,
            "historical_matches": cnt,
            "historical_cancel_rate_pct": rate,
            "match_scope": match_scope,
            "baseline_cancel_rate_pct": 37.04,
        }


STORE = AnalyticsStore()


class DashboardHandler(BaseHTTPRequestHandler):
    """HTTP request handler serving static UI, Plotly bundle, and JSON APIs."""

    def log_message(self, format: str, *args) -> None:
        return  # Quiet console output

    def _send_json(self, payload: dict, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path: Path, cache_max_age: int = 0) -> None:
        if not path.exists() or not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return
        data = path.read_bytes()
        ctype, _ = mimetypes.guess_type(str(path))
        if path.suffix == ".js":
            ctype = "application/javascript; charset=utf-8"
        elif path.suffix == ".html":
            ctype = "text/html; charset=utf-8"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        if cache_max_age > 0:
            self.send_header("Cache-Control", f"public, max-age={cache_max_age}")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        params = parse_qs(parsed.query)

        if path == "/" or path == "/index.html":
            self._send_file(UI_DIR / "index.html")
        elif path == "/static/plotly.min.js":
            self._send_file(PLOTLY_JS_PATH, cache_max_age=86400)
        elif path.startswith("/outputs/") and path.endswith(".png"):
            safe_name = Path(path).name
            self._send_file(OUTPUTS_DIR / safe_name)
        elif path == "/api/meta":
            self._send_json(
                {
                    "filter_options": STORE.filter_options,
                    "cleaning_log": STORE.cleaning_log,
                    "verify_by_month": STORE.verify_by_month,
                    "verify_by_lead": STORE.verify_by_lead,
                    "verify_by_channel": STORE.verify_by_channel,
                    "star_summary": STORE.star_summary,
                    "oracle_validation": STORE.oracle_validation,
                    "kpis_summary": STORE.kpis_summary,
                }
            )
        elif path == "/api/dashboard":
            self._send_json(STORE.dashboard_payload(params))
        elif path == "/api/risk-check":
            self._send_json(STORE.evaluate_risk(params))
        else:
            self.send_error(HTTPStatus.NOT_FOUND, "Endpoint not found")


def main() -> None:
    parser = argparse.ArgumentParser(description="Hotel Booking Analysis Local Web UI")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8501)
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), DashboardHandler)
    print(f"Hotel Booking Analytics UI running at http://{args.host}:{args.port}")
    print("Press Ctrl+C to stop the server.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
        server.server_close()


if __name__ == "__main__":
    main()
