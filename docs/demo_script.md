# 3–4 Minute Demo Video Script: Hotel Booking and Cancellation Analysis

**Target Duration**: ~3 minutes 30 seconds  
**Audience**: Hiring Managers, Analytics Leads, Hospitality Stakeholders  
**Screens to Show**: `README.md` / `outputs/cleaning_log.csv` → `outputs/verification.md` → `docs/star_schema.md` & `sql/` → Power BI Desktop (3 pages) → `docs/insights.md`

---

### [0:00 – 0:35] Hook & Business Problem
> *(Show `README.md` KPI summary & `outputs/chart_monthly_cancellation.png`)*

"Hi everyone—today I'm walking through my end-to-end analytics project, **Hotel Booking and Cancellation Analysis**, built on the Antonio et al. Hotel Booking Demand dataset covering **119,390 bookings** across a City Hotel and a Resort Hotel from July 2015 to August 2017.

In hospitality, unsold rooms are perishable revenue. Across this portfolio, **37.04% of bookings—44,224 reservations—were cancelled**, representing **16.72 million** in lost potential room revenue against **26.00 million** realized. My goal was to diagnose *why* bookings cancel, quantify the financial exposure, and design a **leakage-free high-risk booking flag** that revenue managers can act on before arrival."

---

### [0:35 – 1:25] Data Quality, Leakage Prevention & Engineering
> *(Show `scripts/02_clean.py` and `outputs/cleaning_log.csv`)*

"Before building any KPIs, I profiled all 32 columns and enforced four strict engineering rules:
1. **No target leakage**: `reservation_status` and `reservation_status_date` reflect post-outcome events, so I excluded them from every risk feature and the star schema fact table.
2. **Arrival-month basis**: Because there is no booking-date column, every time metric is explicitly anchored to scheduled **arrival month**.
3. **Zero silent row drops**: I flagged and logged every anomaly in `cleaning_log.csv`—including **715 zero-night stays** (`35` cancelled, `13` No-Show), **180 zero-guest rows**, **488 missing countries** filled as `'Unknown'`, **1,169 `'Undefined'` meals** standardized to `'SC'`, and two `adr` outliers (`-6.38` floored to `0`, and `5400.0` median-imputed while preserving `adr_raw`).
4. **Duplicate transparency**: Because the PMS extract has no `booking_id`, I kept both `clean_with_dupes.csv` (**119,390** rows, **37.04%** cancel rate) as our primary operational view and `clean_no_dupes.csv` (**87,396** rows, **27.49%** cancel rate) as a sensitivity bound."

---

### [1:25 – 2:10] Dual-Engine Verification, Star Schema & Oracle SQL
> *(Show `outputs/verification.md`, `docs/star_schema.md`, and `sql/03_queries.sql`)*

"To ensure KPIs are 100% trustworthy, I cross-verified cancellation rates across **arrival month**, **year-month**, **channel & market segment**, and **lead-time buckets** in both `pandas` and ANSI SQL. All four tables—70 grouped rows in total—matched **row-for-row with zero mismatches**.

I then modeled the data into an 8-table **star schema** (`fact_bookings` at the `booking_id` grain joined to 7 dimensions including `dim_date`, `dim_hotel`, `dim_channel`, `dim_country`, `dim_room`, `dim_deposit_meal`, and `dim_customer_type`), and wrote production-ready **Oracle 19c / XE 21c** DDL, external-table load scripts, analytic window-function queries, and four reporting views—validating the join and view logic locally via SQLite3."

---

### [2:10 – 3:00] Power BI Interactive Dashboard Walkthrough
> *(Switch to Power BI Desktop: Page 1 → Page 2 → Page 3)*

"In Power BI Desktop, I connected the star schema CSVs using single-direction `1:*` relationships and built custom DAX measures for Cancellation Rate, ADR, Lost Revenue, Non-Refundable Share, and High-Risk Share:
- On **Page 1**, executive KPI cards and the `Year > Month > Day` arrival trend show **City Hotel** cancelling at **41.73%** versus **27.76%** at **Resort Hotel**, with cancellation rates peaking in **June (41.46%)** and **April (40.80%)**, and revenue loss peaking in **August (3.03M)**.
- On **Page 2**, lead-time and deposit visuals show cancellation risk climbing monotonically from **9.63%** (`0–7` days) to **67.66%** (`365+` days), while our `Country > Channel` drill-down highlights **Portugal (`PRT`)** at **56.64%** (`8.58M` lost revenue) and **TA/TO Groups** at **65.20%**.
- On **Page 3**, filtering to `high_risk_flag = 1` isolates our highest-exposure cohort."

---

### [3:00 – 3:35] High-Risk Insights, Recommendations & Limitations
> *(Show `outputs/chart_high_risk_profile.png` and `docs/insights.md`)*

"Our leakage-free `high_risk_flag` captures just **22.62%** of bookings—driven by `Non Refund` deposits (**99.36%** cancel rate), prior cancellations (**91.64%**), and long-lead `TA/TO` transient bookings with zero special requests (**78.92%**)—yet accounts for **50.39% of all cancellations** at an **82.53%** cancellation rate.

My top three recommendations are:
1. Enforce upfront settlement and `T-60`/`T-30` release cutoffs on `Non Refund` group/OTA blocks.
2. Trigger automated `T-30`/`T-14` reconfirmation and special-request upsells for long-lead `TA/TO` transients.
3. Require deposit holds for returning guests with prior cancellations and shift volume toward direct channels (**15.58%** cancel rate).

Thank you for watching—all code, SQL scripts, and documentation are available in the repository."
