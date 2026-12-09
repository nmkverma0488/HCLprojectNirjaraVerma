# Problem Statement & KPI Definitions

## 1. Business Problem Statement
Hotel properties face persistent revenue leakage and inventory distortion from booking cancellations and no-shows. Across **119,390** reservations spanning **July 2015 to August 2017** at **City Hotel** and **Resort Hotel** (`data/hotel_booking.csv`), **44,224** bookings (`37.0416%`) failed to convert into realized stays, putting **16,721,917.29** in potential room revenue at risk.

Because hotels sell a perishable asset (room-nights), high cancellation rates force revenue managers to choose between:
- **Under-booking**, leaving rooms unsold when late cancellations occur, or
- **Over-booking**, risking guest displacement ("walking" guests) and reputational damage when cancellations fall below forecast.

This analysis quantifies cancellation patterns by **arrival seasonality**, **booking channel**, **lead time**, **deposit policy**, and **guest history**—and defines an operational, **leakage-free high-risk booking flag** to enable proactive overbooking, deposit, and confirmation policies before arrival.

---

## 2. Analytical Scope & Methodological Rules
1. **Definition of "Month" (Arrival Month)**: The dataset contains no booking creation date (`booking_date`). Therefore, **"month" and all time-series KPIs are defined strictly on scheduled ARRIVAL date** (`arrival_date_year`, `arrival_date_month`, `arrival_date_day_of_month`).
2. **Target Leakage Exclusion**: Post-outcome fields `reservation_status` (`Check-Out`, `Canceled`, `No-Show`) and `reservation_status_date` are strictly excluded from all predictive/risk features and `high_risk_flag`.
3. **Primary vs. Sensitivity Dataset**:
   - **Primary (`data/clean_with_dupes.csv`, `119,390` rows)**: Used for all operational KPIs and the Power BI star schema because the PMS export has no `booking_id` and identical rows frequently reflect legitimate multi-room / group / OTA reservations.
   - **Sensitivity (`data/clean_no_dupes.csv`, `87,396` rows)**: Exact duplicate rows removed (`31,994` rows) to bound uncertainty.

---

## 3. Core KPI Definitions & Verified Results

*(All figures computed by [06_analysis_charts.py](file:///c:/Users/Nirjara%20Verma/OneDrive/Documents/Desktop/Project%20HCL/scripts/06_analysis_charts.py) and persisted in [kpis_summary.json](file:///c:/Users/Nirjara%20Verma/OneDrive/Documents/Desktop/Project%20HCL/outputs/kpis_summary.json).)*

| KPI | Definition / Formula | Primary (`clean_with_dupes`) | Sensitivity (`clean_no_dupes`) |
| :--- | :--- | ---: | ---: |
| **Total Bookings** | `COUNT(booking_id)` | **119,390** | 87,396 |
| **Cancelled Bookings** | `SUM(is_canceled)` (includes Canceled + No-Show) | **44,224** | 24,025 |
| **Cancellation Rate** | `Cancelled Bookings / Total Bookings` | **37.0416%** | 27.4898% |
| **ADR (Average Daily Rate)** | `AVG(adr)` after outlier handling (`< 0` floored to `0`, `> 1000` median-imputed) | **101.79** *(median: 94.56)* | 106.28 *(median: 98.10)* |
| **Lost Revenue from Cancellations** | `SUM(adr × total_nights)` for `is_canceled = 1` | **16,721,917.29** | 11,478,723.15 |
| **Realized Revenue** | `SUM(adr × total_nights)` for `is_canceled = 0` | **25,996,324.21** | 22,976,960.13 |
| **Non-Refundable Deposit Share** | `COUNT(deposit_type = 'Non Refund') / Total Bookings` | **12.2179%** *(14,587 rows)* | 1.1877% *(1,038 rows)* |
| **Average Lead Time** | `AVG(lead_time)` in days between booking and arrival | **104.01 days** *(median: 69.0)* | 79.89 days *(median: 49.0)* |
| **Repeat-Guest Share** | `COUNT(is_repeated_guest = 1) / Total Bookings` | **3.1912%** *(3,810 rows)* | 3.9075% *(3,415 rows)* |
| **High-Risk Booking Share** | `COUNT(high_risk_flag = 1) / Total Bookings` | **22.6158%** *(27,001 rows)* | 12.5326% *(10,953 rows)* |
| **High-Risk Cancellation Rate** | `Cancelled High-Risk / Total High-Risk` | **82.5303%** *(22,284 canceled)* | 59.8831% *(6,559 canceled)* |

---

## 4. Property-Level Baseline (`outputs/kpi_by_hotel.csv`)

| Hotel | Total Bookings | Share | Cancelled | Cancellation Rate | Avg ADR | Avg Lead Time | Lost Revenue |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **City Hotel** | 79,330 | 66.45% | 33,102 | **41.7270%** | 105.24 | 109.74 days | 10,879,739.95 |
| **Resort Hotel** | 40,060 | 33.55% | 11,122 | **27.7634%** | 94.95 | 92.68 days | 5,842,177.34 |
