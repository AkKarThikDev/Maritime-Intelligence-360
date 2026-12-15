USE maritime_intelligence;

CREATE TABLE IF NOT EXISTS fact_weather_ocean (
    WeatherOceanKey BIGINT NOT NULL AUTO_INCREMENT,

    DateKey INT NOT NULL,
    LocationKey INT NOT NULL,

    CurrentSpeedMean DECIMAL(12,6) NOT NULL,
    CurrentSpeedMax DECIMAL(12,6) NOT NULL,

    EastwardCurrentMean DECIMAL(12,6) NOT NULL,
    NorthwardCurrentMean DECIMAL(12,6) NOT NULL,

    EastwardCurrentMax DECIMAL(12,6) NOT NULL,
    NorthwardCurrentMax DECIMAL(12,6) NOT NULL,

    PRIMARY KEY (WeatherOceanKey),

    UNIQUE KEY uq_weather_location_date
        (LocationKey, DateKey),

    CONSTRAINT fk_weather_date
        FOREIGN KEY (DateKey)
        REFERENCES dim_date(DateKey),

    CONSTRAINT fk_weather_location
        FOREIGN KEY (LocationKey)
        REFERENCES dim_location(LocationKey)

) ENGINE=InnoDB;