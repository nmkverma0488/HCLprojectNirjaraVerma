# Power BI Desktop Build Guide (`Hotel Booking and Cancellation Analysis`)

> **Important**: You build the `.pbix` file yourself in **Power BI Desktop (Windows)** using the star-schema CSV files generated in `data/star/` by `scripts/05_build_star.py`. No `.pbix` binary is generated automatically by scripts.

---

## 1. Data Loading & Model Setup

1. Open **Power BI Desktop (Windows)** → **Get Data** → **Text/CSV**.
2. Load all **8 files** from `data/star/`:
   - `fact_bookings.csv`
   - `dim_date.csv`
   - `dim_hotel.csv`
   - `dim_customer_type.csv`
   - `dim_channel.csv`
   - `dim_country.csv`
   - `dim_room.csv`
   - `dim_deposit_meal.csv`
3. In **Transform Data (Power Query Editor)**, verify column data types before clicking **Close & Apply**:
   - `dim_date[full_date]`: **Date**
   - All `*_key` and `booking_id` columns: **Whole Number**
   - `fact_bookings[adr]`, `fact_bookings[adr_raw]`, `fact_bookings[lost_revenue]`: **Decimal Number** (or Fixed Decimal Currency)
   - Flag columns (`is_canceled`, `is_repeated_guest`, `high_risk_flag`, `is_zero_night`, `is_zero_guest`, etc.): **Whole Number**
4. **Mark Date Table & Sort Columns**:
   - Right-click `dim_date` → **Mark as date table** → select `dim_date[full_date]`.
   - Select `dim_date[month_name]` → **Column tools** → **Sort by column** → `month_num`.
   - Select `dim_date[month_short]` → **Sort by column** → `month_num`.
   - Optional sort column for `lead_time_bucket` in `fact_bookings`: add a calculated column `Lead Bucket Sort = SWITCH(fact_bookings[lead_time_bucket], "0-7", 1, "8-30", 2, "31-90", 3, "91-180", 4, "181-365", 5, "365+", 6, 99)` and sort `lead_time_bucket` by `Lead Bucket Sort`.

---

## 2. Star Schema Relationships

In **Model view**, verify or create the following **7 active relationships** (all **One-to-Many `1:*`**, **Single** cross-filter direction from Dimension → `fact_bookings`):

| From (1 Side) | To (`*` Side) | Cardinality | Cross-Filter Direction |
| :--- | :--- | :--- | :--- |
| `dim_date[date_key]` | `fact_bookings[date_key]` | `1 : *` | Single |
| `dim_hotel[hotel_key]` | `fact_bookings[hotel_key]` | `1 : *` | Single |
| `dim_customer_type[customer_type_key]` | `fact_bookings[customer_type_key]` | `1 : *` | Single |
| `dim_channel[channel_key]` | `fact_bookings[channel_key]` | `1 : *` | Single |
| `dim_country[country_key]` | `fact_bookings[country_key]` | `1 : *` | Single |
| `dim_room[room_key]` | `fact_bookings[room_key]` | `1 : *` | Single |
| `dim_deposit_meal[deposit_meal_key]` | `fact_bookings[deposit_meal_key]` | `1 : *` | Single |

*(Hide all foreign keys `*_key` in `fact_bookings` from Report view so report authors filter only through dimensions.)*

---

## 3. Drill-Down Hierarchies

1. **Arrival Calendar Hierarchy (`Year > Month > Day`)**:
   - In the Data pane on `dim_date`, right-click `year` → **Create hierarchy** → rename to `Arrival Date Hierarchy`.
   - Drag `month_name` and then `day_of_month` into `Arrival Date Hierarchy` in order: `year` → `month_name` → `day_of_month`.
2. **Geographic & Channel Drill-Down (`Country > Channel`)**:
   - Because `country` is in `dim_country` and `distribution_channel` / `market_segment` are in `dim_channel`, enable drill-down directly on visuals (e.g., Matrix or Stacked Bar Chart) by placing **`dim_country[country]`**, then **`dim_channel[distribution_channel]`**, then **`dim_channel[market_segment]`** on the **Rows** / **Y-axis** field well in that order.
   - *(Optional single-table hierarchy)*: If you prefer a Data-pane hierarchy object, create calculated columns on `fact_bookings`: `Country_Lvl = RELATED(dim_country[country])` and `Channel_Lvl = RELATED(dim_channel[distribution_channel])`, then group them into a `Country > Channel` hierarchy.

---

## 4. DAX Measures Table (`_Measures`)

Create a blank table (**Home → Enter Data** → name `_Measures`) and add these measures (note: **Month = Arrival Month**):

```dax
Total Bookings =
COUNTROWS ( fact_bookings )

Cancelled Bookings =
CALCULATE (
    COUNTROWS ( fact_bookings ),
    fact_bookings[is_canceled] = 1
)

Realized Bookings =
[Total Bookings] - [Cancelled Bookings]

Cancellation Rate =
DIVIDE ( [Cancelled Bookings], [Total Bookings], 0 )

ADR =
AVERAGE ( fact_bookings[adr] )

Lost Revenue from Cancellations =
SUMX (
    FILTER ( fact_bookings, fact_bookings[is_canceled] = 1 ),
    fact_bookings[adr] * fact_bookings[total_nights]
)

Realized Revenue =
SUMX (
    FILTER ( fact_bookings, fact_bookings[is_canceled] = 0 ),
    fact_bookings[adr] * fact_bookings[total_nights]
)

Non-Refundable Deposit Share =
DIVIDE (
    CALCULATE (
        COUNTROWS ( fact_bookings ),
        dim_deposit_meal[deposit_type] = "Non Refund"
    ),
    [Total Bookings],
    0
)

Average Lead Time (Days) =
AVERAGE ( fact_bookings[lead_time] )

Repeat-Guest Share =
DIVIDE (
    CALCULATE (
        COUNTROWS ( fact_bookings ),
        fact_bookings[is_repeated_guest] = 1
    ),
    [Total Bookings],
    0
)

High-Risk Bookings =
CALCULATE (
    COUNTROWS ( fact_bookings ),
    fact_bookings[high_risk_flag] = 1
)

High-Risk Share =
DIVIDE ( [High-Risk Bookings], [Total Bookings], 0 )

High-Risk Cancellation Rate =
DIVIDE (
    CALCULATE (
        COUNTROWS ( fact_bookings ),
        fact_bookings[high_risk_flag] = 1,
        fact_bookings[is_canceled] = 1
    ),
    [High-Risk Bookings],
    0
)
```

Format percentages (`Cancellation Rate`, `Non-Refundable Deposit Share`, `Repeat-Guest Share`, `High-Risk Share`, `High-Risk Cancellation Rate`) as `0.00%`, currency/revenue (`ADR`, `Lost Revenue from Cancellations`, `Realized Revenue`) as `€#,##0.00` (or `$#,##0.00`), and counts as `#,##0`.

---

## 5. Page Layout & Global Slicers

Use a **16:9 canvas** (`1280 × 720`) with a consistent top header bar and **5 synced slicers** across Pages 1–3 (**View → Sync slicers**):
1. **Hotel**: `dim_hotel[hotel]` (Tile/Dropdown)
2. **Arrival Year**: `dim_date[year]` (Tile)
3. **Arrival Month**: `dim_date[month_name]` (Dropdown)
4. **Channel / Segment**: `dim_channel[distribution_channel]` + `dim_channel[market_segment]` (Dropdown)
5. **Deposit Type**: `dim_deposit_meal[deposit_type]` (Tile/Dropdown)

*(Add a subtle subtitle note on Page 1: `"Note: Time axis reflects Arrival Month (July 2015 – August 2017); primary dataset includes all 119,390 bookings."`)*

---

## 6. Numbered Visual-by-Visual Build Steps

### Page 1: Executive Overview & Arrival Seasonality
1. **KPI Card Row (Top Strip — 6 Cards)**:
   - Card 1: `[Total Bookings]`
   - Card 2: `[Cancellation Rate]`
   - Card 3: `[Lost Revenue from Cancellations]`
   - Card 4: `[ADR]`
   - Card 5: `[Average Lead Time (Days)]`
   - Card 6: `[Non-Refundable Deposit Share]`
2. **Line and Clustered Column Chart (Left 60%) — Arrival Trend with Drill-Down**:
   - **X-axis**: `dim_date[Arrival Date Hierarchy]` (`year > month_name > day_of_month`)
   - **Column Y-axis**: `[Total Bookings]`
   - **Line Y-axis**: `[Cancellation Rate]`
   - Enable drill-down arrows so users can drill from Year (`2015–2017`) → Month → Day of Month.
3. **Clustered Bar Chart (Right 40%) — Hotel Comparison**:
   - **Y-axis**: `dim_hotel[hotel]`
   - **X-axis**: `[Cancellation Rate]` and add `[Lost Revenue from Cancellations]` in Tooltips.
4. **Matrix Visual (Bottom) — Monthly Seasonality Table**:
   - **Rows**: `dim_date[month_name]`
   - **Columns**: `dim_hotel[hotel]`
   - **Values**: `[Total Bookings]`, `[Cancelled Bookings]`, `[Cancellation Rate]`, `[ADR]`, `[Lost Revenue from Cancellations]`.

### Page 2: Cancellation Drivers (Channel, Lead Time, Geography)
5. **Column Chart (Top Left) — Cancellation Rate by Lead-Time Bucket**:
   - **X-axis**: `fact_bookings[lead_time_bucket]` (sorted by `Lead Bucket Sort`)
   - **Y-axis**: `[Cancellation Rate]`
   - **Legend**: `dim_hotel[hotel]`
6. **Clustered Bar Chart (Top Right) — Channel & Market Segment**:
   - **Y-axis**: `dim_channel[market_segment]`
   - **X-axis**: `[Cancellation Rate]`
   - **Tooltips**: `[Total Bookings]`, `[Lost Revenue from Cancellations]`, `[Non-Refundable Deposit Share]`.
7. **Matrix / Bar Chart with Drill-Down (Bottom Left) — Country > Channel Drill-Down**:
   - **Rows / Y-axis**: `dim_country[country]` → `dim_channel[distribution_channel]` → `dim_channel[market_segment]`
   - **Values / X-axis**: `[Total Bookings]`, `[Cancelled Bookings]`, `[Cancellation Rate]`, `[Lost Revenue from Cancellations]`.
   - Apply a Top-15 filter on `dim_country[country]` by `[Total Bookings]` for readability.
8. **100% Stacked Bar Chart or Clustered Column (Bottom Right) — Deposit Type & Customer Type**:
   - **X-axis**: `dim_deposit_meal[deposit_type]`
   - **Y-axis**: `[Cancellation Rate]`
   - **Tooltips**: `[Total Bookings]`, `[Lost Revenue from Cancellations]`.

### Page 3: High-Risk Booking Profile & Operational Flags
9. **KPI Card Pair (Top Left)**:
   - `[High-Risk Share]` and `[High-Risk Cancellation Rate]` (compare visually against `[Cancellation Rate]` baseline).
10. **Clustered Bar Chart (Middle Left) — Risk Tier Comparison**:
    - **Y-axis**: `fact_bookings[high_risk_flag]` (`1 = High Risk`, `0 = Standard Risk`)
    - **X-axis**: `[Cancellation Rate]` and `[Total Bookings]`.
11. **Matrix (Right) — High-Risk Segment Breakdown**:
    - **Rows**: `dim_deposit_meal[deposit_type]`, `fact_bookings[lead_time_bucket]`, `dim_customer_type[customer_type]`
    - **Values**: `[Total Bookings]`, `[Cancellation Rate]`, `[Lost Revenue from Cancellations]`.
    - Filter visual to `fact_bookings[high_risk_flag] = 1`.
12. **Data Quality Callout Table (Bottom)**:
    - Show counts of `is_zero_night`, `is_zero_guest`, `is_adr_outlier`, `is_adr_zero`, and `Repeat-Guest Share` so stakeholders understand operational anomalies without hidden row drops.

---

## 7. Verification Against Python/SQL Outputs
Before finalizing your `.pbix`, confirm on Page 1 (with no slicers selected) that:
- `Total Bookings` = **119,390**
- `Cancelled Bookings` = **44,224**
- `Cancellation Rate` = **37.04%**
- Monthly bars/matrix match [verify_by_month.csv](file:///c:/Users/Nirjara%20Verma/OneDrive/Documents/Desktop/Project%20HCL/outputs/verify_by_month.csv) row-for-row.
