-- ============================================================================
-- File: sql/02_load.sql
-- Target RDBMS: Oracle Database 19c / Oracle XE 21c (ORACLE_LOADER External Tables)
-- Execution Status: WRITTEN ONLY FOR ORACLE (NOT EXECUTED against Oracle here,
--   as Oracle Database is not installed in this local environment).
-- Logic Validation: Source CSV schemas and row counts in data/star/*.csv were
--   verified locally via scripts/05_build_star.py and scripts/05b_verify_oracle_logic.py.
--
-- Prerequisites in Oracle (run as DBA / privileged user once):
--   CREATE OR REPLACE DIRECTORY HOTEL_STAR_DIR AS 'C:\path\to\Project HCL\data\star';
--   GRANT READ, WRITE ON DIRECTORY HOTEL_STAR_DIR TO <your_schema_user>;
-- ============================================================================

-- Clean up external staging tables if they exist
BEGIN
    FOR t IN (
        SELECT table_name FROM user_tables
        WHERE table_name LIKE 'EXT\_%' ESCAPE '\'
    ) LOOP
        EXECUTE IMMEDIATE 'DROP TABLE ' || t.table_name || ' PURGE';
    END LOOP;
END;
/

-- ----------------------------------------------------------------------------
-- 1. External Staging Tables over data/star/*.csv
-- ----------------------------------------------------------------------------

CREATE TABLE ext_dim_date (
    date_key         NUMBER(8),
    full_date        VARCHAR2(10),
    year             NUMBER(4),
    quarter          NUMBER(1),
    quarter_label    VARCHAR2(4),
    month_num        NUMBER(2),
    month_name       VARCHAR2(15),
    month_short      VARCHAR2(3),
    year_month       VARCHAR2(7),
    week_number      NUMBER(2),
    day_of_month     NUMBER(2),
    day_of_week_num  NUMBER(1),
    day_name         VARCHAR2(12),
    is_weekend       NUMBER(1)
)
ORGANIZATION EXTERNAL (
    TYPE ORACLE_LOADER
    DEFAULT DIRECTORY hotel_star_dir
    ACCESS PARAMETERS (
        RECORDS DELIMITED BY NEWLINE
        SKIP 1
        FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
        MISSING FIELD VALUES ARE NULL
    )
    LOCATION ('dim_date.csv')
)
REJECT LIMIT UNLIMITED;

CREATE TABLE ext_dim_hotel (
    hotel_key        NUMBER(10),
    hotel            VARCHAR2(50),
    hotel_type_code  VARCHAR2(10)
)
ORGANIZATION EXTERNAL (
    TYPE ORACLE_LOADER
    DEFAULT DIRECTORY hotel_star_dir
    ACCESS PARAMETERS (
        RECORDS DELIMITED BY NEWLINE
        SKIP 1
        FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
        MISSING FIELD VALUES ARE NULL
    )
    LOCATION ('dim_hotel.csv')
)
REJECT LIMIT UNLIMITED;

CREATE TABLE ext_dim_customer_type (
    customer_type_key  NUMBER(10),
    customer_type      VARCHAR2(30)
)
ORGANIZATION EXTERNAL (
    TYPE ORACLE_LOADER
    DEFAULT DIRECTORY hotel_star_dir
    ACCESS PARAMETERS (
        RECORDS DELIMITED BY NEWLINE
        SKIP 1
        FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
        MISSING FIELD VALUES ARE NULL
    )
    LOCATION ('dim_customer_type.csv')
)
REJECT LIMIT UNLIMITED;

CREATE TABLE ext_dim_channel (
    channel_key           NUMBER(10),
    market_segment        VARCHAR2(30),
    distribution_channel  VARCHAR2(30)
)
ORGANIZATION EXTERNAL (
    TYPE ORACLE_LOADER
    DEFAULT DIRECTORY hotel_star_dir
    ACCESS PARAMETERS (
        RECORDS DELIMITED BY NEWLINE
        SKIP 1
        FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
        MISSING FIELD VALUES ARE NULL
    )
    LOCATION ('dim_channel.csv')
)
REJECT LIMIT UNLIMITED;

CREATE TABLE ext_dim_country (
    country_key      NUMBER(10),
    country          VARCHAR2(15),
    is_domestic_prt  NUMBER(1)
)
ORGANIZATION EXTERNAL (
    TYPE ORACLE_LOADER
    DEFAULT DIRECTORY hotel_star_dir
    ACCESS PARAMETERS (
        RECORDS DELIMITED BY NEWLINE
        SKIP 1
        FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
        MISSING FIELD VALUES ARE NULL
    )
    LOCATION ('dim_country.csv')
)
REJECT LIMIT UNLIMITED;

CREATE TABLE ext_dim_room (
    room_key            NUMBER(10),
    reserved_room_type  VARCHAR2(5),
    assigned_room_type  VARCHAR2(5),
    room_changed        NUMBER(1)
)
ORGANIZATION EXTERNAL (
    TYPE ORACLE_LOADER
    DEFAULT DIRECTORY hotel_star_dir
    ACCESS PARAMETERS (
        RECORDS DELIMITED BY NEWLINE
        SKIP 1
        FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
        MISSING FIELD VALUES ARE NULL
    )
    LOCATION ('dim_room.csv')
)
REJECT LIMIT UNLIMITED;

CREATE TABLE ext_dim_deposit_meal (
    deposit_meal_key  NUMBER(10),
    deposit_type      VARCHAR2(20),
    meal              VARCHAR2(15)
)
ORGANIZATION EXTERNAL (
    TYPE ORACLE_LOADER
    DEFAULT DIRECTORY hotel_star_dir
    ACCESS PARAMETERS (
        RECORDS DELIMITED BY NEWLINE
        SKIP 1
        FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
        MISSING FIELD VALUES ARE NULL
    )
    LOCATION ('dim_deposit_meal.csv')
)
REJECT LIMIT UNLIMITED;

CREATE TABLE ext_fact_bookings (
    booking_id                      NUMBER(10),
    date_key                        NUMBER(8),
    hotel_key                       NUMBER(10),
    customer_type_key               NUMBER(10),
    channel_key                     NUMBER(10),
    country_key                     NUMBER(10),
    room_key                        NUMBER(10),
    deposit_meal_key                NUMBER(10),
    is_canceled                     NUMBER(1),
    lead_time                       NUMBER(5),
    lead_time_bucket                VARCHAR2(10),
    stays_in_weekend_nights         NUMBER(4),
    stays_in_week_nights            NUMBER(4),
    total_nights                    NUMBER(4),
    adults                          NUMBER(4),
    children                        NUMBER(4),
    babies                          NUMBER(4),
    total_guests                    NUMBER(4),
    is_repeated_guest               NUMBER(1),
    previous_cancellations          NUMBER(4),
    previous_bookings_not_canceled  NUMBER(4),
    booking_changes                 NUMBER(4),
    agent                           NUMBER(10),
    company                         NUMBER(10),
    has_agent                       NUMBER(1),
    has_company                     NUMBER(1),
    days_in_waiting_list            NUMBER(5),
    adr                             NUMBER(10, 2),
    adr_raw                         NUMBER(10, 2),
    required_car_parking_spaces     NUMBER(3),
    total_of_special_requests       NUMBER(3),
    is_family                       NUMBER(1),
    is_zero_night                   NUMBER(1),
    is_zero_guest                   NUMBER(1),
    is_adr_outlier                  NUMBER(1),
    is_adr_zero                     NUMBER(1),
    high_risk_flag                  NUMBER(1),
    lost_revenue                    NUMBER(12, 2)
)
ORGANIZATION EXTERNAL (
    TYPE ORACLE_LOADER
    DEFAULT DIRECTORY hotel_star_dir
    ACCESS PARAMETERS (
        RECORDS DELIMITED BY NEWLINE
        SKIP 1
        FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
        MISSING FIELD VALUES ARE NULL
    )
    LOCATION ('fact_bookings.csv')
)
REJECT LIMIT UNLIMITED;

-- ----------------------------------------------------------------------------
-- 2. Direct-Path Load: Dimensions first, then Fact
-- ----------------------------------------------------------------------------

INSERT /*+ APPEND */ INTO dim_date (
    date_key, full_date, year, quarter, quarter_label, month_num,
    month_name, month_short, year_month, week_number, day_of_month,
    day_of_week_num, day_name, is_weekend
)
SELECT
    date_key,
    TO_DATE(full_date, 'YYYY-MM-DD'),
    year, quarter, quarter_label, month_num,
    month_name, month_short, year_month, week_number, day_of_month,
    day_of_week_num, day_name, is_weekend
FROM ext_dim_date;

INSERT /*+ APPEND */ INTO dim_hotel SELECT * FROM ext_dim_hotel;
INSERT /*+ APPEND */ INTO dim_customer_type SELECT * FROM ext_dim_customer_type;
INSERT /*+ APPEND */ INTO dim_channel SELECT * FROM ext_dim_channel;
INSERT /*+ APPEND */ INTO dim_country SELECT * FROM ext_dim_country;
INSERT /*+ APPEND */ INTO dim_room SELECT * FROM ext_dim_room;
INSERT /*+ APPEND */ INTO dim_deposit_meal SELECT * FROM ext_dim_deposit_meal;
COMMIT;

INSERT /*+ APPEND */ INTO fact_bookings SELECT * FROM ext_fact_bookings;
COMMIT;

-- ----------------------------------------------------------------------------
-- 3. Post-Load Row Count Check & Optimizer Statistics
-- ----------------------------------------------------------------------------
BEGIN
    DBMS_STATS.GATHER_SCHEMA_STATS(ownname => USER);
END;
/

SELECT 'dim_date' AS table_name, COUNT(*) AS row_cnt FROM dim_date
UNION ALL SELECT 'dim_hotel', COUNT(*) FROM dim_hotel
UNION ALL SELECT 'dim_customer_type', COUNT(*) FROM dim_customer_type
UNION ALL SELECT 'dim_channel', COUNT(*) FROM dim_channel
UNION ALL SELECT 'dim_country', COUNT(*) FROM dim_country
UNION ALL SELECT 'dim_room', COUNT(*) FROM dim_room
UNION ALL SELECT 'dim_deposit_meal', COUNT(*) FROM dim_deposit_meal
UNION ALL SELECT 'fact_bookings', COUNT(*) FROM fact_bookings;
