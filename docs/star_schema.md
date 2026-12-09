# Star Schema Data Model (`Hotel Booking and Cancellation Analysis`)

## 1. Fact Table Grain
- **Table**: `fact_bookings` (`119,390` rows, `38` columns)
- **Grain**: **One row per hotel booking record** from `data/clean_with_dupes.csv`, uniquely identified by the surrogate primary key `booking_id` (`1` to `119,390`).
- **Time Dimension Basis**: `date_key` represents the **scheduled arrival date** (`YYYYMMDD`), because the source dataset has no booking creation date (`booking_date`).
- **Leakage Exclusion**: Post-outcome leakage fields (`reservation_status` and `reservation_status_date`) are excluded from `fact_bookings` and all risk flags.

---

## 2. Entity-Relationship Diagram (Mermaid)

```mermaid
erDiagram
    fact_bookings {
        int booking_id PK
        int date_key FK
        int hotel_key FK
        int customer_type_key FK
        int channel_key FK
        int country_key FK
        int room_key FK
        int deposit_meal_key FK
        int is_canceled
        int lead_time
        string lead_time_bucket
        int stays_in_weekend_nights
        int stays_in_week_nights
        int total_nights
        int adults
        int children
        int babies
        int total_guests
        int is_repeated_guest
        int previous_cancellations
        int previous_bookings_not_canceled
        int booking_changes
        int agent
        int company
        int has_agent
        int has_company
        int days_in_waiting_list
        float adr
        float adr_raw
        int required_car_parking_spaces
        int total_of_special_requests
        int is_family
        int is_zero_night
        int is_zero_guest
        int is_adr_outlier
        int is_adr_zero
        int high_risk_flag
        float lost_revenue
    }

    dim_date {
        int date_key PK
        date full_date
        int year
        int quarter
        string quarter_label
        int month_num
        string month_name
        string month_short
        string year_month
        int week_number
        int day_of_month
        int day_of_week_num
        string day_name
        int is_weekend
    }

    dim_hotel {
        int hotel_key PK
        string hotel
        string hotel_type_code
    }

    dim_customer_type {
        int customer_type_key PK
        string customer_type
    }

    dim_channel {
        int channel_key PK
        string market_segment
        string distribution_channel
    }

    dim_country {
        int country_key PK
        string country
        int is_domestic_prt
    }

    dim_room {
        int room_key PK
        string reserved_room_type
        string assigned_room_type
        int room_changed
    }

    dim_deposit_meal {
        int deposit_meal_key PK
        string deposit_type
        string meal
    }

    dim_date ||--o{ fact_bookings : "arrival date"
    dim_hotel ||--o{ fact_bookings : "property"
    dim_customer_type ||--o{ fact_bookings : "customer segment"
    dim_channel ||--o{ fact_bookings : "booking channel"
    dim_country ||--o{ fact_bookings : "guest country"
    dim_room ||--o{ fact_bookings : "room assignment"
    dim_deposit_meal ||--o{ fact_bookings : "deposit and meal"
```

---

## 3. Table Catalog & Row Counts

All tables are generated deterministically by [05_build_star.py](file:///c:/Users/Nirjara%20Verma/OneDrive/Documents/Desktop/Project%20HCL/scripts/05_build_star.py) into `data/star/` with verified referential integrity (`0` null foreign keys, `0` orphan keys, `0` duplicate primary keys).

| Table | Role | Primary Key | Rows | Columns | Description |
| :--- | :--- | :--- | ---: | ---: | :--- |
| `fact_bookings` | Fact | `booking_id` | 119,390 | 38 | Booking measures, cancellation outcome (`is_canceled`), lead time, ADR, nights, guests, quality flags, `high_risk_flag`, and `lost_revenue`. |
| `dim_date` | Dimension | `date_key` | 793 | 14 | Arrival calendar from `2015-07-01` to `2017-08-31` (`YYYYMMDD` key, year, quarter, month, week, day-of-week, weekend flag). |
| `dim_hotel` | Dimension | `hotel_key` | 2 | 3 | Property dimension (`City Hotel` = `CITY`, `Resort Hotel` = `RESORT`). |
| `dim_customer_type` | Dimension | `customer_type_key` | 4 | 2 | Customer booking type (`Contract`, `Group`, `Transient`, `Transient-Party`). |
| `dim_channel` | Dimension | `channel_key` | 26 | 3 | Combined `market_segment` × `distribution_channel` pairs. |
| `dim_country` | Dimension | `country_key` | 178 | 3 | Guest ISO-3 country codes (`177` codes + `'Unknown'`) and `is_domestic_prt` flag for Portugal (`PRT`). |
| `dim_room` | Dimension | `room_key` | 75 | 4 | Unique combinations of `reserved_room_type`, `assigned_room_type`, and `room_changed` indicator. |
| `dim_deposit_meal` | Dimension | `deposit_meal_key` | 11 | 3 | Unique combinations of `deposit_type` (`No Deposit`, `Non Refund`, `Refundable`) and standardized `meal` (`BB`, `FB`, `HB`, `SC`). |

---

## 4. Design Notes
1. **Conformed Surrogate Keys**: All dimensions use integer surrogate keys (`1..N` or `YYYYMMDD` for `dim_date`) to keep Power BI relationships fast, single-directional (`1:*`), and free of composite joins.
2. **Combined Role-Playing/Junk Dimensions**:
   - `dim_channel` pairs `market_segment` and `distribution_channel` (`26` observed pairs) so cross-channel/segment slicers and drill-downs work from one compact dimension.
   - `dim_room` captures `reserved_room_type`, `assigned_room_type`, and `room_changed` (`75` observed combinations) to analyze room reassignment impact on cancellations.
   - `dim_deposit_meal` pairs low-cardinality policy attributes (`deposit_type` × `meal`, `11` combinations) to keep the fact table narrow.
3. **Precomputed Additive Column (`lost_revenue`)**: Stored on `fact_bookings` as `is_canceled * adr * total_nights` so SQL views and Power BI `SUM()` aggregations avoid row-by-row iterators while remaining 100% consistent with `SUMX`.
