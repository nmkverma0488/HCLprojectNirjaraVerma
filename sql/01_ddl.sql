-- ============================================================================
-- File: sql/01_ddl.sql
-- Target RDBMS: Oracle Database 19c / Oracle XE 21c (compatible syntax)
-- Execution Status: WRITTEN ONLY FOR ORACLE (NOT EXECUTED against Oracle here,
--   as Oracle Database is not installed in this local environment).
-- Logic Validation: Equivalent table structure, keys, and star-schema joins
--   were built and validated locally via scripts/05_build_star.py and
--   scripts/05b_verify_oracle_logic.py (SQLite3 against data/star/*.csv).
-- ============================================================================

-- Drop tables in dependency order if re-running in Oracle 19c / XE 21c
BEGIN
    FOR t IN (
        SELECT table_name FROM user_tables
        WHERE table_name IN (
            'FACT_BOOKINGS',
            'DIM_DEPOSIT_MEAL',
            'DIM_ROOM',
            'DIM_COUNTRY',
            'DIM_CHANNEL',
            'DIM_CUSTOMER_TYPE',
            'DIM_HOTEL',
            'DIM_DATE'
        )
    ) LOOP
        EXECUTE IMMEDIATE 'DROP TABLE ' || t.table_name || ' CASCADE CONSTRAINTS PURGE';
    END LOOP;
END;
/

-- ----------------------------------------------------------------------------
-- Dimension Tables
-- ----------------------------------------------------------------------------

CREATE TABLE dim_date (
    date_key         NUMBER(8)     NOT NULL,
    full_date        DATE          NOT NULL,
    year             NUMBER(4)     NOT NULL,
    quarter          NUMBER(1)     NOT NULL,
    quarter_label    VARCHAR2(4)   NOT NULL,
    month_num        NUMBER(2)     NOT NULL,
    month_name       VARCHAR2(15)  NOT NULL,
    month_short      VARCHAR2(3)   NOT NULL,
    year_month       VARCHAR2(7)   NOT NULL,
    week_number      NUMBER(2)     NOT NULL,
    day_of_month     NUMBER(2)     NOT NULL,
    day_of_week_num  NUMBER(1)     NOT NULL,
    day_name         VARCHAR2(12)  NOT NULL,
    is_weekend       NUMBER(1)     NOT NULL,
    CONSTRAINT pk_dim_date PRIMARY KEY (date_key),
    CONSTRAINT uq_dim_date_full UNIQUE (full_date),
    CONSTRAINT chk_dim_date_weekend CHECK (is_weekend IN (0, 1))
);

CREATE TABLE dim_hotel (
    hotel_key        NUMBER(10)    NOT NULL,
    hotel            VARCHAR2(50)  NOT NULL,
    hotel_type_code  VARCHAR2(10)  NOT NULL,
    CONSTRAINT pk_dim_hotel PRIMARY KEY (hotel_key),
    CONSTRAINT uq_dim_hotel_name UNIQUE (hotel)
);

CREATE TABLE dim_customer_type (
    customer_type_key  NUMBER(10)    NOT NULL,
    customer_type      VARCHAR2(30)  NOT NULL,
    CONSTRAINT pk_dim_customer_type PRIMARY KEY (customer_type_key),
    CONSTRAINT uq_dim_cust_type UNIQUE (customer_type)
);

CREATE TABLE dim_channel (
    channel_key           NUMBER(10)    NOT NULL,
    market_segment        VARCHAR2(30)  NOT NULL,
    distribution_channel  VARCHAR2(30)  NOT NULL,
    CONSTRAINT pk_dim_channel PRIMARY KEY (channel_key),
    CONSTRAINT uq_dim_channel_pair UNIQUE (market_segment, distribution_channel)
);

CREATE TABLE dim_country (
    country_key      NUMBER(10)    NOT NULL,
    country          VARCHAR2(15)  NOT NULL,
    is_domestic_prt  NUMBER(1)     NOT NULL,
    CONSTRAINT pk_dim_country PRIMARY KEY (country_key),
    CONSTRAINT uq_dim_country_iso UNIQUE (country),
    CONSTRAINT chk_dim_country_prt CHECK (is_domestic_prt IN (0, 1))
);

CREATE TABLE dim_room (
    room_key            NUMBER(10)   NOT NULL,
    reserved_room_type  VARCHAR2(5)  NOT NULL,
    assigned_room_type  VARCHAR2(5)  NOT NULL,
    room_changed        NUMBER(1)    NOT NULL,
    CONSTRAINT pk_dim_room PRIMARY KEY (room_key),
    CONSTRAINT uq_dim_room_combo UNIQUE (reserved_room_type, assigned_room_type, room_changed),
    CONSTRAINT chk_dim_room_chg CHECK (room_changed IN (0, 1))
);

CREATE TABLE dim_deposit_meal (
    deposit_meal_key  NUMBER(10)    NOT NULL,
    deposit_type      VARCHAR2(20)  NOT NULL,
    meal              VARCHAR2(15)  NOT NULL,
    CONSTRAINT pk_dim_deposit_meal PRIMARY KEY (deposit_meal_key),
    CONSTRAINT uq_dim_dep_meal UNIQUE (deposit_type, meal)
);

-- ----------------------------------------------------------------------------
-- Fact Table (Grain: 1 row per booking_id from clean_with_dupes.csv)
-- Note: reservation_status and reservation_status_date are excluded (target leakage).
-- ----------------------------------------------------------------------------

CREATE TABLE fact_bookings (
    booking_id                      NUMBER(10)     NOT NULL,
    date_key                        NUMBER(8)      NOT NULL,
    hotel_key                       NUMBER(10)     NOT NULL,
    customer_type_key               NUMBER(10)     NOT NULL,
    channel_key                     NUMBER(10)     NOT NULL,
    country_key                     NUMBER(10)     NOT NULL,
    room_key                        NUMBER(10)     NOT NULL,
    deposit_meal_key                NUMBER(10)     NOT NULL,
    is_canceled                     NUMBER(1)      NOT NULL,
    lead_time                       NUMBER(5)      NOT NULL,
    lead_time_bucket                VARCHAR2(10)   NOT NULL,
    stays_in_weekend_nights         NUMBER(4)      NOT NULL,
    stays_in_week_nights            NUMBER(4)      NOT NULL,
    total_nights                    NUMBER(4)      NOT NULL,
    adults                          NUMBER(4)      NOT NULL,
    children                        NUMBER(4)      NOT NULL,
    babies                          NUMBER(4)      NOT NULL,
    total_guests                    NUMBER(4)      NOT NULL,
    is_repeated_guest               NUMBER(1)      NOT NULL,
    previous_cancellations          NUMBER(4)      NOT NULL,
    previous_bookings_not_canceled  NUMBER(4)      NOT NULL,
    booking_changes                 NUMBER(4)      NOT NULL,
    agent                           NUMBER(10)     NOT NULL,
    company                         NUMBER(10)     NOT NULL,
    has_agent                       NUMBER(1)      NOT NULL,
    has_company                     NUMBER(1)      NOT NULL,
    days_in_waiting_list            NUMBER(5)      NOT NULL,
    adr                             NUMBER(10, 2)  NOT NULL,
    adr_raw                         NUMBER(10, 2)  NOT NULL,
    required_car_parking_spaces     NUMBER(3)      NOT NULL,
    total_of_special_requests       NUMBER(3)      NOT NULL,
    is_family                       NUMBER(1)      NOT NULL,
    is_zero_night                   NUMBER(1)      NOT NULL,
    is_zero_guest                   NUMBER(1)      NOT NULL,
    is_adr_outlier                  NUMBER(1)      NOT NULL,
    is_adr_zero                     NUMBER(1)      NOT NULL,
    high_risk_flag                  NUMBER(1)      NOT NULL,
    lost_revenue                    NUMBER(12, 2)  NOT NULL,
    CONSTRAINT pk_fact_bookings PRIMARY KEY (booking_id),
    CONSTRAINT fk_fact_date          FOREIGN KEY (date_key)          REFERENCES dim_date (date_key),
    CONSTRAINT fk_fact_hotel         FOREIGN KEY (hotel_key)         REFERENCES dim_hotel (hotel_key),
    CONSTRAINT fk_fact_customer_type FOREIGN KEY (customer_type_key) REFERENCES dim_customer_type (customer_type_key),
    CONSTRAINT fk_fact_channel       FOREIGN KEY (channel_key)       REFERENCES dim_channel (channel_key),
    CONSTRAINT fk_fact_country       FOREIGN KEY (country_key)       REFERENCES dim_country (country_key),
    CONSTRAINT fk_fact_room          FOREIGN KEY (room_key)          REFERENCES dim_room (room_key),
    CONSTRAINT fk_fact_deposit_meal  FOREIGN KEY (deposit_meal_key)  REFERENCES dim_deposit_meal (deposit_meal_key),
    CONSTRAINT chk_fact_canceled     CHECK (is_canceled IN (0, 1)),
    CONSTRAINT chk_fact_high_risk    CHECK (high_risk_flag IN (0, 1))
);

-- ----------------------------------------------------------------------------
-- Indexes on Foreign Keys & Analytical Filter Columns
-- ----------------------------------------------------------------------------

CREATE INDEX ix_fact_date_key          ON fact_bookings (date_key);
CREATE INDEX ix_fact_hotel_key         ON fact_bookings (hotel_key);
CREATE INDEX ix_fact_customer_type_key ON fact_bookings (customer_type_key);
CREATE INDEX ix_fact_channel_key       ON fact_bookings (channel_key);
CREATE INDEX ix_fact_country_key       ON fact_bookings (country_key);
CREATE INDEX ix_fact_room_key          ON fact_bookings (room_key);
CREATE INDEX ix_fact_deposit_meal_key  ON fact_bookings (deposit_meal_key);
CREATE INDEX ix_fact_lead_bucket       ON fact_bookings (lead_time_bucket);
CREATE INDEX ix_fact_risk_canceled     ON fact_bookings (high_risk_flag, is_canceled);

COMMENT ON TABLE fact_bookings IS 'Hotel booking demand fact table (grain: 1 row per booking_id from clean_with_dupes.csv; arrival-date basis).';
