-- ============================================================
-- MARITIME INTELLIGENCE
-- PORT ACTIVITY STAR SCHEMA TABLES
-- ============================================================

USE maritime_intelligence;


-- ============================================================
-- DROP EXISTING PORT TABLES
-- ============================================================

DROP TABLE IF EXISTS fact_port_activity;

DROP TABLE IF EXISTS dim_port;


-- ============================================================
-- DIM PORT
-- ============================================================

CREATE TABLE dim_port (

    PortKey INT NOT NULL,

    PortID VARCHAR(150) NOT NULL,

    PortName VARCHAR(255) NULL,

    PortFlag VARCHAR(20) NULL,

    PortLatitude DECIMAL(9,6) NULL,

    PortLongitude DECIMAL(9,6) NULL,

    PRIMARY KEY (PortKey),

    UNIQUE KEY uq_dim_port_id (PortID),

    INDEX idx_dim_port_name (PortName),

    INDEX idx_dim_port_flag (PortFlag),

    INDEX idx_dim_port_coordinates (
        PortLatitude,
        PortLongitude
    )

) ENGINE=InnoDB;


-- ============================================================
-- FACT PORT ACTIVITY
-- Grain:
-- One detected vessel port-visit event
-- ============================================================

CREATE TABLE fact_port_activity (

    PortActivityKey BIGINT NOT NULL,

    EventID VARCHAR(150) NOT NULL,

    VisitID VARCHAR(150) NOT NULL,

    DateKey INT NOT NULL,

    VesselKey INT NOT NULL,

    CountryKey INT NOT NULL,

    VesselTypeKey INT NOT NULL,

    StartPortKey INT NOT NULL,

    EndPortKey INT NOT NULL,

    StartTimestamp DATETIME NOT NULL,

    EndTimestamp DATETIME NOT NULL,

    DurationHours DECIMAL(12,3) NOT NULL,

    Latitude DECIMAL(9,6) NOT NULL,

    Longitude DECIMAL(9,6) NOT NULL,

    Confidence TINYINT NULL,

    StartAtDock BOOLEAN NULL,

    EndAtDock BOOLEAN NULL,

    StartDistanceFromShoreKm DECIMAL(12,3) NULL,

    EndDistanceFromShoreKm DECIMAL(12,3) NULL,

    StartDistanceFromPortKm DECIMAL(12,3) NULL,

    EndDistanceFromPortKm DECIMAL(12,3) NULL,

    PRIMARY KEY (PortActivityKey),

    UNIQUE KEY uq_fact_port_event (EventID),

    UNIQUE KEY uq_fact_port_visit (VisitID),

    INDEX idx_port_fact_date (DateKey),

    INDEX idx_port_fact_vessel (VesselKey),

    INDEX idx_port_fact_country (CountryKey),

    INDEX idx_port_fact_vessel_type (VesselTypeKey),

    INDEX idx_port_fact_start_port (StartPortKey),

    INDEX idx_port_fact_end_port (EndPortKey),

    INDEX idx_port_fact_date_vessel (
        DateKey,
        VesselKey
    ),

    INDEX idx_port_fact_country_date (
        CountryKey,
        DateKey
    ),

    CONSTRAINT fk_port_fact_date

        FOREIGN KEY (DateKey)

        REFERENCES dim_date (DateKey),


    CONSTRAINT fk_port_fact_vessel

        FOREIGN KEY (VesselKey)

        REFERENCES dim_vessel (VesselKey),


    CONSTRAINT fk_port_fact_country

        FOREIGN KEY (CountryKey)

        REFERENCES dim_country (CountryKey),


    CONSTRAINT fk_port_fact_vessel_type

        FOREIGN KEY (VesselTypeKey)

        REFERENCES dim_vessel_type (VesselTypeKey),


    CONSTRAINT fk_port_fact_start_port

        FOREIGN KEY (StartPortKey)

        REFERENCES dim_port (PortKey),


    CONSTRAINT fk_port_fact_end_port

        FOREIGN KEY (EndPortKey)

        REFERENCES dim_port (PortKey)

) ENGINE=InnoDB;


-- ============================================================
-- VERIFY
-- ============================================================

SHOW TABLES;

DESCRIBE dim_port;

DESCRIBE fact_port_activity;