# Executive Insights & High-Risk Booking Profile

*(Every metric below is computed directly from `data/clean_with_dupes.csv` via [03_verify.py](file:///c:/Users/Nirjara%20Verma/OneDrive/Documents/Desktop/Project%20HCL/scripts/03_verify.py) and [06_analysis_charts.py](file:///c:/Users/Nirjara%20Verma/OneDrive/Documents/Desktop/Project%20HCL/scripts/06_analysis_charts.py), with outputs saved in `outputs/`.)*

---

## 1. Executive Summary
- Across **119,390** scheduled arrivals (July 2015 – August 2017), **44,224** bookings were cancelled (**37.0416%** overall cancellation rate), representing **16,721,917.29** in lost room revenue against **25,996,324.21** in realized revenue.
- **City Hotel** accounts for **66.45%** of bookings (`79,330`) and exhibits a **41.7270%** cancellation rate (**10,879,739.95** lost revenue), substantially higher than **Resort Hotel** (`40,060` bookings, **27.7634%** cancellation rate, **5,842,177.34** lost revenue).
- Peak arrival volume occurs in **August** (`13,877` bookings, `37.7531%` cancel rate, **3,027,558.37** lost revenue), while cancellation rates peak in **June** (**41.4572%**) and **April** (**40.7972%**).

![Arrival-Month Booking Volume & Cancellation Rate by Hotel](../outputs/chart_monthly_cancellation.png)

---

## 2. High-Risk Booking Profile (Leakage-Free)

A deterministic, leakage-free rule (`high_risk_flag = 1`, strictly excluding `reservation_status` and `reservation_status_date`) identifies bookings matching **any** of three pre-arrival risk criteria:
1. `deposit_type = 'Non Refund'`, **OR**
2. `previous_cancellations > 0`, **OR**
3. `lead_time > 90 days` AND `total_of_special_requests = 0` AND `distribution_channel = 'TA/TO'` AND `customer_type = 'Transient'`.

### High-Risk Tier vs. Overall Baseline

| Cohort | Bookings | Share of Total | Cancelled | Cancellation Rate | Share of All Cancellations | Lost Revenue |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **High-Risk Profile (`high_risk_flag = 1`)** | **27,001** | **22.62%** | **22,284** | **82.5303%** | **50.39%** | **7,283,742.34** |
| Standard Risk (`high_risk_flag = 0`) | 92,389 | 77.38% | 21,940 | 23.7474% | 49.61% | 9,438,174.95 |
| **Overall Baseline (All Bookings)** | **119,390** | **100.00%** | **44,224** | **37.0416%** | **100.00%** | **16,721,917.29** |

> **Key Takeaway**: Just **22.62%** of bookings (`high_risk_flag = 1`) generate **50.39% of all cancellations** (`22,284` of `44,224`), cancelling at **82.5303%** — more than **2.2×** the overall baseline (**37.0416%**) and **3.5×** the standard-risk tier (**23.7474%**).

### Individual High-Risk Drivers (Pre-Arrival Features)

| Risk Dimension | High-Risk Segment | Bookings | Cancel Rate vs. `37.04%` Baseline | Key Comparison |
| :--- | :--- | ---: | ---: | :--- |
| **Deposit Type** | `Non Refund` | 14,587 | **99.3624%** | vs. `28.3770%` (`No Deposit`) and `22.2222%` (`Refundable`); avg lead time `212.91` days |
| **Prior History** | `previous_cancellations > 0` | 6,484 | **91.6410%** | vs. `33.9061%` for guests with `0` prior cancellations |
| **Lead Time** | `181–365` days / `365+` days | 21,544 / 3,148 | **55.4540%** / **67.6620%** | Monotonic climb from `9.6323%` (`0–7` days) to `67.6620%` (`365+` days) |
| **Channel / Segment** | `TA/TO` + `Groups` | 17,111 | **65.1978%** | `TA/TO` + `Online TA` is `36.8386%` (largest volume: `56,153` bookings, `10.21M` lost rev); `Direct / Direct` is only `15.5833%` |
| **Customer Type** | `Transient` | 89,613 | **40.7463%** | vs. `25.4299%` (`Transient-Party`) and `10.2253%` (`Group`) |
| **Country** | `PRT` (Portugal Domestic) | 48,590 | **56.6351%** | Accounts for `40.70%` of bookings and `8,580,682.22` lost revenue vs. `23.5946%` for international guests (`70,800` bookings) |

![Lead Time & Deposit Type Cancellation Drivers](../outputs/chart_lead_time_deposit.png)

![High-Risk Booking Profile vs Overall Cancellation Rate](../outputs/chart_high_risk_profile.png)

### Secondary Behavioral Signals
- **Engagement Protects Revenue**: Bookings with `0` special requests cancel at **47.7204%** (`70,318` bookings), whereas bookings with ≥1 special request cancel at **21.7395%** (`49,072` bookings).
- **Loyalty Cuts Risk by >60%**: Repeat guests (`3.1912%` of bookings, `n = 3,810`) cancel at only **14.4882%** vs. **37.7851%** for first-time guests.
- **Room Reassignment (`room_changed = 1`)**: Bookings where assigned room differed from reserved room (`14,917` rows) show only a **5.3764%** cancellation rate vs. **41.5629%** when unchanged — primarily because room reassignments typically occur shortly before or at check-in (avg lead time `63.79` days vs `109.75` days).

---

## 3. Business Recommendations

1. **Audit & Restructure `Non Refund` Group/OTA Allotments (Target: `14,587` bookings, `99.36%` cancel rate)**:
   - Investigate why `Non Refund` records cancel almost universally (`14,494 / 14,587`, heavily concentrated in `clean_with_dupes` bulk records and `212.91`-day average lead times). Require **upfront card authorization/settlement at booking** and enforce automated release cutoffs (`T-60` and `T-30` days) for unpaid group/OTA allotments rather than holding dead inventory.
2. **Deploy Tiered Reconfirmation & Overbooking for Long-Lead `TA/TO` Transient Bookings (`>90` days, `0` special requests)**:
   - Automate SMS/email itinerary reconfirmation and upsell prompts (airport transfer, room preference, breakfast) at `T-30` and `T-14` days for the `19,363` bookings matching `Transient + TA/TO + Lead > 90d + 0 Special Requests` (**78.92%** cancel rate). Turning passive bookings into engaged guests (`≥1` special request) is associated with a **26 percentage-point** lower cancellation rate (`21.74%` vs `47.72%`).
3. **Require Guaranteed Deposit / Pre-Authorization for Repeat Cancellers (`previous_cancellations > 0`)**:
   - Guests with prior cancellations (`6,484` bookings) re-cancel at **91.6410%** (`1,342,043.88` lost revenue). Flag returning profiles in the PMS at booking time to require a refundable 1-night deposit hold or shorter free-cancellation window.
4. **Shift Channel Mix Toward Direct & Repeat Guests**:
   - `Direct / Direct` (`15.5833%` cancel rate) and `is_repeated_guest = 1` (`14.4882%` cancel rate) deliver less than half the portfolio cancellation rate (`37.04%`). Incentivize OTA first-time guests (especially from high-volume markets `GBR` `20.22%`, `FRA` `18.57%`, `ESP` `25.41%`, `DEU` `16.71%`) to join direct loyalty programs upon check-out.
5. **Apply Dynamic Overbooking Caps by Arrival Month & Hotel**:
   - Calibrate City Hotel overbooking buffers higher during spring/early-summer peaks (**April `40.80%`**, **June `41.46%`** overall) using `high_risk_flag` share on the books (`T-14` days) rather than a flat annual buffer.

---

## 4. Limitations & Caveats
1. **No Booking Creation Date (`booking_date`)**: All monthly trends use **arrival month**. Booking pace curves (`days_before_arrival` snapshot curves) cannot be reconstructed directly from a single static extract.
2. **Duplicate Ambiguity (`31,994` exact duplicate rows)**: Without a `booking_id`, exact duplicates cannot be definitively separated into multi-room group blocks vs. PMS export artifacts. Reporting both `clean_with_dupes.csv` (**37.0416%**) and `clean_no_dupes.csv` (**27.4898%**) bounds this uncertainty; notably, `Non Refund` volume drops from `14,587` (`99.36%` cancel) to `1,038` when deduplicated.
3. **Historical Window (July 2015 – August 2017) & Geography**: Data covers two Portuguese hotels (`City Hotel` in Lisbon, `Resort Hotel` in Algarve) prior to post-2020 travel behavior shifts; thresholds should be recalibrated on recent PMS history before live deployment.
4. **Room-Change Reverse Causality**: `room_changed = 1` (`5.38%` cancel rate) reflects operational assignments mostly made near arrival for surviving bookings and should **not** be treated as a pre-booking causal lever.
