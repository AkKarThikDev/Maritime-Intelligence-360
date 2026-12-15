USE maritime_intelligence;

CREATE TABLE IF NOT EXISTS dim_commodity (
    CommodityKey INT NOT NULL,
    HSCode VARCHAR(10) NOT NULL,
    CommodityName VARCHAR(150) NOT NULL,
    PRIMARY KEY (CommodityKey),
    UNIQUE KEY uq_dim_commodity_hscode (HSCode)
) ENGINE=InnoDB;


CREATE TABLE IF NOT EXISTS dim_trade_flow (
    TradeFlowKey INT NOT NULL,
    FlowCode VARCHAR(5) NOT NULL,
    FlowName VARCHAR(50) NOT NULL,
    PRIMARY KEY (TradeFlowKey),
    UNIQUE KEY uq_dim_trade_flow_code (FlowCode)
) ENGINE=InnoDB;


CREATE TABLE IF NOT EXISTS fact_trade (
    TradeKey BIGINT NOT NULL,
    DateKey INT NOT NULL,
    ReporterCountryKey INT NOT NULL,
    PartnerCountryKey INT NOT NULL,
    CommodityKey INT NOT NULL,
    TradeFlowKey INT NOT NULL,
    TradeValueUSD DECIMAL(20,2) NOT NULL,

    PRIMARY KEY (TradeKey),

    UNIQUE KEY uq_fact_trade_grain (
        DateKey,
        ReporterCountryKey,
        PartnerCountryKey,
        CommodityKey,
        TradeFlowKey
    ),

    FOREIGN KEY (DateKey)
        REFERENCES dim_date(DateKey),

    FOREIGN KEY (ReporterCountryKey)
        REFERENCES dim_country(CountryKey),

    FOREIGN KEY (PartnerCountryKey)
        REFERENCES dim_country(CountryKey),

    FOREIGN KEY (CommodityKey)
        REFERENCES dim_commodity(CommodityKey),

    FOREIGN KEY (TradeFlowKey)
        REFERENCES dim_trade_flow(TradeFlowKey)

) ENGINE=InnoDB;