-- ============================================================
-- MARITIME INTELLIGENCE
-- STAR SCHEMA TABLE CREATION
-- ============================================================

USE maritime_intelligence;


-- ============================================================
-- DROP EXISTING TABLES
-- ============================================================
-- Fact table must be dropped first because it contains
-- foreign keys referencing dimension tables.

DROP TABLE IF EXISTS fact_vessel_activity;

DROP TABLE IF EXISTS dim_location;
DROP TABLE IF EXISTS dim_country;
DROP TABLE IF EXISTS dim_gear_type;
DROP TABLE IF EXISTS dim_vessel_type;
DROP TABLE IF EXISTS dim_vessel;
DROP TABLE IF EXISTS dim_date;


-- ============================================================
-- DIM DATE
-- ============================================================

CREATE TABLE dim_date (

    DateKey INT NOT NULL,

    Date DATE NOT NULL,

    Year SMALLINT NOT NULL,

    Quarter VARCHAR(2) NOT NULL,

    MonthNumber TINYINT NOT NULL,

    MonthName VARCHAR(20) NOT NULL,

    MonthShort VARCHAR(3) NOT NULL,

    WeekNumber TINYINT NOT NULL,

    Day TINYINT NOT NULL,

    DayName VARCHAR(20) NOT NULL,

    DayOfWeek TINYINT NOT NULL,

    IsWeekend BOOLEAN NOT NULL,

    PRIMARY KEY (DateKey),

    UNIQUE KEY uq_dim_date_date (Date)

) ENGINE=InnoDB;


-- ============================================================
-- DIM VESSEL
-- ============================================================

CREATE TABLE dim_vessel (

    VesselKey INT NOT NULL,

    vesselId VARCHAR(100) NOT NULL,

    mmsi VARCHAR(20) NULL,

    imo VARCHAR(20) NULL,

    shipName VARCHAR(255) NULL,

    callsign VARCHAR(100) NULL,

    flag VARCHAR(20) NULL,

    vesselType VARCHAR(100) NULL,

    geartype VARCHAR(100) NULL,

    PRIMARY KEY (VesselKey),

    UNIQUE KEY uq_dim_vessel_id (vesselId),

    INDEX idx_dim_vessel_mmsi (mmsi),

    INDEX idx_dim_vessel_imo (imo),

    INDEX idx_dim_vessel_flag (flag),

    INDEX idx_dim_vessel_type (vesselType)

) ENGINE=InnoDB;


-- ============================================================
-- DIM VESSEL TYPE
-- ============================================================

CREATE TABLE dim_vessel_type (

    VesselTypeKey INT NOT NULL,

    VesselType VARCHAR(100) NOT NULL,

    PRIMARY KEY (VesselTypeKey),

    UNIQUE KEY uq_dim_vessel_type (VesselType)

) ENGINE=InnoDB;


-- ============================================================
-- DIM GEAR TYPE
-- ============================================================

CREATE TABLE dim_gear_type (

    GearTypeKey INT NOT NULL,

    GearType VARCHAR(100) NOT NULL,

    PRIMARY KEY (GearTypeKey),

    UNIQUE KEY uq_dim_gear_type (GearType)

) ENGINE=InnoDB;


-- ============================================================
-- DIM COUNTRY
-- ============================================================

CREATE TABLE dim_country (

    CountryKey INT NOT NULL,

    CountryCode VARCHAR(20) NOT NULL,

    PRIMARY KEY (CountryKey),

    UNIQUE KEY uq_dim_country_code (CountryCode)

) ENGINE=InnoDB;


-- ============================================================
-- DIM LOCATION
-- ============================================================

CREATE TABLE dim_location (

    LocationKey INT NOT NULL,

    Latitude DECIMAL(5,2) NOT NULL,

    Longitude DECIMAL(6,2) NOT NULL,

    PRIMARY KEY (LocationKey),

    UNIQUE KEY uq_dim_location_coordinates (
        Latitude,
        Longitude
    ),

    INDEX idx_dim_location_latitude (Latitude),

    INDEX idx_dim_location_longitude (Longitude)

) ENGINE=InnoDB;


-- ============================================================
-- FACT VESSEL ACTIVITY
-- ============================================================

CREATE TABLE fact_vessel_activity (

    ActivityKey BIGINT NOT NULL,

    DateKey INT NOT NULL,

    VesselKey INT NOT NULL,

    CountryKey INT NOT NULL,

    VesselTypeKey INT NOT NULL,

    GearTypeKey INT NOT NULL,

    LocationKey INT NOT NULL,

    hours DECIMAL(10,2) NOT NULL,

    lat DECIMAL(5,2) NOT NULL,

    lon DECIMAL(6,2) NOT NULL,

    entryTimestamp DATETIME NULL,

    exitTimestamp DATETIME NULL,

    firstTransmissionDate DATETIME NULL,

    lastTransmissionDate DATETIME NULL,

    PRIMARY KEY (ActivityKey),

    INDEX idx_fact_date (DateKey),

    INDEX idx_fact_vessel (VesselKey),

    INDEX idx_fact_country (CountryKey),

    INDEX idx_fact_vessel_type (VesselTypeKey),

    INDEX idx_fact_gear_type (GearTypeKey),

    INDEX idx_fact_location (LocationKey),

    INDEX idx_fact_date_vessel (
        DateKey,
        VesselKey
    ),

    INDEX idx_fact_country_date (
        CountryKey,
        DateKey
    ),

    CONSTRAINT fk_fact_date
        FOREIGN KEY (DateKey)
        REFERENCES dim_date (DateKey),

    CONSTRAINT fk_fact_vessel
        FOREIGN KEY (VesselKey)
        REFERENCES dim_vessel (VesselKey),

    CONSTRAINT fk_fact_country
        FOREIGN KEY (CountryKey)
        REFERENCES dim_country (CountryKey),

    CONSTRAINT fk_fact_vessel_type
        FOREIGN KEY (VesselTypeKey)
        REFERENCES dim_vessel_type (VesselTypeKey),

    CONSTRAINT fk_fact_gear_type
        FOREIGN KEY (GearTypeKey)
        REFERENCES dim_gear_type (GearTypeKey),

    CONSTRAINT fk_fact_location
        FOREIGN KEY (LocationKey)
        REFERENCES dim_location (LocationKey)

) ENGINE=InnoDB;


-- ============================================================
-- VERIFY TABLES
-- ============================================================

SHOW TABLES;