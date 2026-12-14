# Hotel Booking and Cancellation Analysis

End-to-end data analytics portfolio project in the **Travel, Transport & Food (Hospitality)** domain analyzing **119,390** hotel reservations (**City Hotel** and **Resort Hotel**, July 2015 – August 2017) from the Antonio et al. Hotel Booking Demand dataset.

The project covers reproducible profiling and leakage-free cleaning in Python (`pandas`), row-by-row SQL verification, star-schema dimensional modeling, Oracle 19c / XE 21c SQL scripts & analytic views, a Power BI Desktop build guide, and executive revenue-protection insights.

---

## Key Rules & Analytical Framing
- **Time Dimension = Arrival Month**: The dataset has no `booking_date` column; all monthly metrics use **scheduled arrival month** (`arrival_date`).
- **Zero Target Leakage**: Post-outcome columns (`reservation_status`, `reservation_status_date`) are strictly excluded from all engineered risk features and `high_risk_flag`.
- **No Silent Row Deletions**: Every anomaly (zero-night stays, zero-guest rows, missing `country`, missing `children`, `"Undefined"` meal, negative/extreme `adr`, null `agent`/`company`, exact duplicates) is flagged, imputed transparently, and logged in [outputs/cleaning_log.csv](outputs/cleaning_log.csv).
- **Duplicate Ambiguity Handled Explicitly**: Both `data/clean_with_dupes.csv` (`119,390` rows, primary dashboard dataset) and `data/clean_no_dupes.csv` (`87,396` rows, deduplicated sensitivity dataset) are produced and reported.

---

## Project Structure

```text
Project HCL/
├── PLAN.md                              # 7-phase execution plan, checks & assumptions
├── README.md                            # Project documentation & results summary
├── requirements.txt                     # Python dependencies
├── .gitignore                           # Excludes large raw/cleaned CSVs & caches
├── data/
│   ├── hotel_booking.csv                # Raw input dataset (excluded from git)
│   ├── clean_with_dupes.csv             # Primary cleaned dataset (excluded from git)
│   ├── clean_no_dupes.csv               # Deduplicated dataset (excluded from git)
│   └── star/                            # 8 star-schema CSVs (excluded from git)
├── scripts/
│   ├── 01_profile.py                    # Phase 1: dataset profiling & anomaly counts
│   ├── 02_clean.py                      # Phase 1: cleaning, features & cleaning_log.csv
│   ├── 03_verify.py                     # Phase 2: pandas cancellation aggregations
│   ├── 04_verify_sql.sql                # Phase 2: ANSI SQL verification queries
│   ├── 04_run_sql_verify.py             # Phase 2: SQL runner (DuckDB/SQLite3) & row diff
│   ├── 05_build_star.py                 # Phase 3: star-schema builder & integrity checks
│   ├── 05b_verify_oracle_logic.py       # Phase 4: local SQLite3 validation of star views
│   └── 06_analysis_charts.py            # Phase 6: KPIs, driver tables & PNG charts
├── sql/                                 # Written for Oracle 19c / XE 21c (not executed on Oracle)
│   ├── 01_ddl.sql                       # Star-schema tables, PKs, FKs, constraints, indexes
│   ├── 02_load.sql                      # ORACLE_LOADER external tables & direct-path load
│   ├── 03_queries.sql                   # Window-function analytical queries
│   └── 04_views.sql                     # 4 reporting views (month, channel, lead, risk)
├── docs/
│   ├── star_schema.md                   # Mermaid ERD, fact grain & table catalog
│   ├── powerbi_guide.md                 # Data model, DAX measures & step-by-step visuals
│   ├── problem_statement_and_kpis.md    # Business framing & KPI definitions
│   ├── data_quality_report.md           # Issue-by-issue audit & decisions
│   ├── insights.md                      # High-risk profile, recommendations & limitations
│   └── demo_script.md                   # 3–4 minute walkthrough script
└── outputs/
    ├── cleaning_log.csv                 # Before/after cleaning audit log
    ├── verification.md                  # Pandas vs. SQL row-by-row match report
    ├── verify_by_*.csv                  # Pandas & SQL verification tables
    ├── kpis_summary.json                # All portfolio & segment KPIs
    ├── chart_monthly_cancellation.png   # Seasonality chart
    ├── chart_lead_time_deposit.png      # Lead-time & deposit chart
    └── chart_high_risk_profile.png      # High-risk profile comparison chart
```

---

## How to Run

### 1. Setup Environment
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
Place the raw CSV at `data/hotel_bookings.csv` or `data/hotel_booking.csv`.

### 2. Run the Pipeline
```powershell
python scripts/01_profile.py
python scripts/02_clean.py
python scripts/03_verify.py
python scripts/04_run_sql_verify.py
python scripts/05_build_star.py
python scripts/05b_verify_oracle_logic.py
python scripts/06_analysis_charts.py
```

### 3. Optional: Load into Oracle Database (19c / XE 21c)
1. Create an Oracle directory object pointing to `data/star/`:
   ```sql
   CREATE OR REPLACE DIRECTORY hotel_star_dir AS 'C:\path\to\Project HCL\data\star';
   GRANT READ, WRITE ON DIRECTORY hotel_star_dir TO your_user;
   ```
2. Run [sql/01_ddl.sql](sql/01_ddl.sql), [sql/02_load.sql](sql/02_load.sql), [sql/04_views.sql](sql/04_views.sql), and [sql/03_queries.sql](sql/03_queries.sql) in SQL*Plus / SQL Developer.

### 4. Build Power BI Dashboard
Follow [docs/powerbi_guide.md](docs/powerbi_guide.md) in **Power BI Desktop (Windows)** to connect `data/star/*.csv`, configure the 7 relationships, paste the `_Measures` DAX expressions, and build the 3 report pages.

---

## Verified Results Summary

| Metric | Primary (`clean_with_dupes.csv`) | Sensitivity (`clean_no_dupes.csv`) |
| :--- | ---: | ---: |
| **Total Bookings** | **119,390** | 87,396 |
| **Cancelled Bookings** | **44,224** | 24,025 |
| **Cancellation Rate** | **37.0416%** | 27.4898% |
| **Average Daily Rate (ADR)** | **101.79** *(median 94.56)* | 106.28 *(median 98.10)* |
| **Lost Revenue from Cancellations** | **16,721,917.29** | 11,478,723.15 |
| **Non-Refundable Deposit Share** | **12.2179%** | 1.1877% |
| **Average Lead Time** | **104.01 days** | 79.89 days |
| **Repeat-Guest Share** | **3.1912%** | 3.9075% |
| **High-Risk Share / Cancel Rate** | **22.62%** / **82.5303%** | 12.53% / 59.8831% |

- **Pandas vs. SQL Verification**: All 4 tables (`verify_by_month` = 12 rows, `verify_by_year_month` = 26 rows, `verify_by_channel_segment` = 26 rows, `verify_by_lead_bucket` = 6 rows) matched row-for-row with **0 mismatches** ([outputs/verification.md](outputs/verification.md)).
- **High-Risk Profile**: Bookings matching `high_risk_flag = 1` (`Non Refund` deposit, `previous_cancellations > 0`, or `Transient + TA/TO + Lead > 90d + 0 Special Requests`) represent **22.62%** of volume (`27,001` rows) but account for **50.39%** of all cancellations (**82.5303%** cancel rate vs. **37.0416%** baseline).

![Arrival-Month Cancellation Trend](outputs/chart_monthly_cancellation.png)
![High-Risk Profile](outputs/chart_high_risk_profile.png)

---

## Power BI Dashboard Screenshots *(Placeholders)*
github link:
https://github.com/nmkverma0488/HCLprojectNirjaraVerma.git
Author:
Nirjara Verma
Once you build the `.pbix` locally using [docs/powerbi_guide.md](docs/powerbi_guide.md), export page screenshots to `docs/screenshots/` and replace the placeholders below:
- **Page 1 — Executive Overview & Arrival Seasonality**: `![Executive Overview](docs/screenshots/page1_executive_overview.png)` *(Placeholder — to be captured from Power BI Desktop)*
- **Page 2 — Channel, Lead Time & Country Drill-Down**: `![Drivers & Drill-Down](docs/screenshots/page2_drivers_drilldown.png)` *(Placeholder — to be captured from Power BI Desktop)*
- **Page 3 — High-Risk Profile & Data Quality Audit**: `![High-Risk Profile](docs/screenshots/page3_high_risk_audit.png)` *(Placeholder — to be captured from Power BI Desktop)*
