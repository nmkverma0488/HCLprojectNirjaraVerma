# Data Quality Report

## 1. Overview
- **Source File**: `data/hotel_booking.csv` (`119,390` rows × `32` columns, July 2015 – August 2017)
- **Profiling Script**: [01_profile.py](file:///c:/Users/Nirjara%20Verma/OneDrive/Documents/Desktop/Project%20HCL/scripts/01_profile.py)
- **Cleaning Script**: [02_clean.py](file:///c:/Users/Nirjara%20Verma/OneDrive/Documents/Desktop/Project%20HCL/scripts/02_clean.py)
- **Audit Log**: [cleaning_log.csv](file:///c:/Users/Nirjara%20Verma/OneDrive/Documents/Desktop/Project%20HCL/outputs/cleaning_log.csv)
- **Core Principle**: **Zero rows were silently deleted.** Every anomaly was flagged, imputed with documented business rules, or retained in a dedicated comparison dataset (`clean_no_dupes.csv`). Post-cleaning null count across all columns is **0**.

---

## 2. Issue-by-Issue Audit

| # | Issue | Rows Affected | % of Raw (`119,390`) | Decision Taken | Rationale |
| :-: | :--- | ---: | ---: | :--- | :--- |
| 1 | **Exact duplicate rows** (no `booking_id` in source) | 31,994 | 26.7979% | Exported both `clean_with_dupes.csv` (`119,390` rows) and `clean_no_dupes.csv` (`87,396` rows). Primary dashboard uses `clean_with_dupes.csv`. | Without a unique booking ID, identical rows often represent legitimate bulk/group/OTA reservations for the same date, room type, and rate (`Non Refund` drops from `14,587` to `1,038` if deduplicated). Both views are preserved for transparency (`37.0416%` vs `27.4898%` cancellation rate). |
| 2 | **Missing `company` ID** | 112,593 | 94.3069% | Filled nulls with `0` (`No Company`) and added binary `has_company` flag. | Corporate company codes only apply to corporate-contract bookings (`5.69%` of rows); filling `0` preserves integer typing and avoids dropping `94.3%` of records. |
| 3 | **Missing `agent` ID** | 16,340 | 13.6862% | Filled nulls with `0` (`No Agent`) and added binary `has_agent` flag. | Direct and non-agency bookings legitimately have no travel agent ID; `0` preserves clean integer joins. |
| 4 | **Zero ADR (`adr == 0`)** | 1,959 | 1.6408% | Retained all rows unchanged and flagged via `is_adr_zero = 1`. | Zero-rate stays correspond to complimentary rooms, promotional vouchers, or zero-night adjustments; deleting them would distort occupancy and channel counts. |
| 5 | **`meal == 'Undefined'`** | 1,169 | 0.9791% | Standardized `'Undefined'` to `'SC'` (Self Catering / no meal package). | Per the Antonio et al. dataset specification, `'Undefined'` and `'SC'` both denote bookings without an included meal package. |
| 6 | **Zero-night stays** (`weekend + week nights == 0`) | 715 | 0.5989% | Retained all `715` rows and flagged via `is_zero_night = 1`. | Breakdown: **680** Check-Out (`is_canceled = 0`) and **35** cancelled (`is_canceled = 1`, comprising **22** `Canceled` + **13** `No-Show`). Retaining and flagging preserves day-use/walk-in/adjustment records while letting analysts exclude them via filter if needed. |
| 7 | **Missing `country` ISO code** | 488 | 0.4087% | Filled nulls with `'Unknown'`. | Keeps bookings in all revenue and cancellation aggregations while surfacing unmapped guest origin in `dim_country`. |
| 8 | **Zero-guest bookings** (`adults + children + babies == 0`) | 180 | 0.1508% | Retained all `180` rows and flagged via `is_zero_guest = 1`. | Likely represents administrative blocks, room-only charges, or PMS entry omissions (`25` canceled; `149` have `adr == 0`). Flagging allows optional exclusion in guest-per-room metrics without silent loss. |
| 9 | **`Undefined` `distribution_channel` / `market_segment`** | 5 (`dc`) / 2 (`ms`) | 0.0042% | Retained `'Undefined'` as an explicit dimension member. | Tiny volume (`5` rows); keeping them prevents orphan dimension keys in `dim_channel`. |
| 10 | **Missing `children` count** | 4 | 0.0034% | Filled nulls with `0` and cast `children` from `float64` to `int64`. | Only 4 records (`0.0034%`) lack `children`; `0` is the modal value (`>92%` of bookings have 0 children) and enables clean integer arithmetic for `total_guests`. |
| 11 | **Negative ADR (`adr < 0`)** | 1 | 0.0008% | Floored `-6.38` to `0.0`, flagged `is_adr_outlier = 1`, and preserved `adr_raw`. | A negative daily room rate (`-6.38`, Resort Hotel Check-Out) reflects a billing credit/adjustment and would distort revenue KPIs if left negative. |
| 12 | **Extreme ADR (`adr > 1000`)** | 1 | 0.0008% | Imputed `5400.0` using matching `(hotel, reserved_room_type, year, month)` median (`new max = 510.0`), flagged `is_adr_outlier = 1`, preserved `adr_raw`. | A single 1-night City Hotel Room `A` cancellation in March 2016 had `adr = 5400.0` (likely decimal omission of `54.00`), skewing overall mean ADR from `101.79` to `101.83` and inflating lost revenue by ~`5,346`. |

---

## 3. Target Leakage Audit
The raw dataset contains two post-outcome columns:
- `reservation_status` (`Check-Out`, `Canceled`, `No-Show`)
- `reservation_status_date` (date the status last changed, often on or before cancellation/check-out)

Both columns directly encode or occur after the cancellation decision. To prevent target leakage:
- Neither column is referenced anywhere in `high_risk_flag` or engineered features.
- Neither column is included in `fact_bookings` (`data/star/fact_bookings.csv`).
- They are used **only** in Phase 1 data quality reporting to distinguish `Canceled` (`22`) vs. `No-Show` (`13`) among the `35` cancelled zero-night stays.
