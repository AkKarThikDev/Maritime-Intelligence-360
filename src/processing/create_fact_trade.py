# ============================================================
# CREATE FACT TRADE
# PowerBI_Maritim_Intelligence
# ============================================================

import json
import os
import getpass

import pandas as pd
import mysql.connector
import pycountry


# ============================================================
# PROJECT CONFIGURATION
# ============================================================

BASE_DIR = os.path.abspath(
    os.path.join(
        os.path.dirname(__file__),
        "..",
        ".."
    )
)


INPUT_FILE = os.path.join(
    BASE_DIR,
    "data",
    "raw",
    "trade",
    "comtrade_india_trade_bilateral_final.json"
)


DIM_COMMODITY_FILE = os.path.join(
    BASE_DIR,
    "data",
    "processed",
    "dimensions",
    "dim_commodity.csv"
)


DIM_TRADE_FLOW_FILE = os.path.join(
    BASE_DIR,
    "data",
    "processed",
    "dimensions",
    "dim_trade_flow.csv"
)


OUTPUT_DIR = os.path.join(
    BASE_DIR,
    "data",
    "processed",
    "trade"
)


OUTPUT_FILE = os.path.join(
    OUTPUT_DIR,
    "fact_trade.csv"
)


os.makedirs(
    OUTPUT_DIR,
    exist_ok=True
)


# ============================================================
# MYSQL CONFIGURATION
# ============================================================

DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "database": "maritime_intelligence"
}


# ============================================================
# COMTRADE COUNTRY CODE → ISO3
# ============================================================

# Comtrade uses numeric M49-style reporter/partner codes.
#
# Example:
# India      = 699
# UAE        = 784
# China      = 156
# USA        = 842
# Saudi      = 682
#
# pycountry provides numeric → alpha-3 conversion.


def numeric_country_to_iso3(code):

    if pd.isna(code):
        return None

    try:
        numeric_code = int(float(code))
    except (ValueError, TypeError):
        return None

    # --------------------------------------------------------
    # Explicit Comtrade country-code corrections
    # --------------------------------------------------------
    # pycountry does not resolve these two codes correctly
    # in the current environment.
    #
    # 699 = India
    # 842 = United States
    # --------------------------------------------------------

    explicit_mapping = {
        699: "IND",
        842: "USA",
    }

    if numeric_code in explicit_mapping:
        return explicit_mapping[numeric_code]

    # --------------------------------------------------------
    # General numeric ISO/M49 lookup
    # --------------------------------------------------------

    country = pycountry.countries.get(
        numeric=str(numeric_code).zfill(3)
    )

    if country is not None:
        return country.alpha_3.upper()

    return None

# ============================================================
# START
# ============================================================

print("=" * 70)
print("CREATE FACT TRADE")
print("=" * 70)


# ============================================================
# LOAD COMTRADE JSON
# ============================================================

print("\nLoading Comtrade raw data...")


with open(
    INPUT_FILE,
    "r",
    encoding="utf-8"
) as file:

    raw_data = json.load(file)


# ============================================================
# HANDLE JSON STRUCTURE
# ============================================================

if isinstance(
    raw_data,
    dict
):

    if "data" in raw_data:

        records = raw_data["data"]

    elif "dataset" in raw_data:

        records = raw_data["dataset"]

    else:

        raise ValueError(
            "Could not find 'data' or 'dataset' "
            "inside Comtrade JSON."
        )

elif isinstance(
    raw_data,
    list
):

    records = raw_data

else:

    raise ValueError(
        "Unexpected Comtrade JSON structure."
    )


df = pd.DataFrame(
    records
)


print(
    "Input records:",
    len(df)
)


if df.empty:

    raise ValueError(
        "Comtrade dataset is empty."
    )


# ============================================================
# DISPLAY COLUMNS
# ============================================================

print("\nAvailable columns:")

print(
    df.columns.tolist()
)


# ============================================================
# REQUIRED COMTRADE COLUMNS
# ============================================================

required_columns = [
    "reporterCode",
    "partnerCode",
    "flowCode",
    "cmdCode",
    "period",
    "primaryValue"
]


missing_columns = [
    column
    for column in required_columns
    if column not in df.columns
]


if missing_columns:

    raise ValueError(
        "Missing required Comtrade columns: "
        f"{missing_columns}"
    )


# ============================================================
# LOAD TRADE DIMENSIONS
# ============================================================

print("\nLoading trade dimensions...")


dim_commodity = pd.read_csv(
    DIM_COMMODITY_FILE
)


dim_trade_flow = pd.read_csv(
    DIM_TRADE_FLOW_FILE
)


print(
    "Commodity dimension:",
    len(dim_commodity),
    "rows"
)


print(
    "Trade flow dimension:",
    len(dim_trade_flow),
    "rows"
)


# ============================================================
# DISPLAY DIMENSION STRUCTURE
# ============================================================

print(
    "\nDimCommodity columns:"
)

print(
    dim_commodity.columns.tolist()
)


print(
    "\nDimTradeFlow columns:"
)

print(
    dim_trade_flow.columns.tolist()
)


# ============================================================
# FIND COMMODITY COLUMNS
# ============================================================

if "CommodityKey" not in dim_commodity.columns:

    raise ValueError(
        "CommodityKey column missing from dim_commodity.csv"
    )


if "HSCode" not in dim_commodity.columns:

    raise ValueError(
        "HSCode column missing from dim_commodity.csv"
    )


# ============================================================
# FIND TRADE FLOW COLUMNS
# ============================================================

if "TradeFlowKey" not in dim_trade_flow.columns:

    raise ValueError(
        "TradeFlowKey column missing from dim_trade_flow.csv"
    )


if "FlowCode" not in dim_trade_flow.columns:

    raise ValueError(
        "FlowCode column missing from dim_trade_flow.csv"
    )


print(
    "\nCommodity key column: CommodityKey"
)


print(
    "Commodity code column: HSCode"
)


print(
    "Trade flow key column: TradeFlowKey"
)


print(
    "Trade flow code column: FlowCode"
)


# ============================================================
# CONNECT TO MYSQL
# ============================================================

print("\nConnecting to MySQL...")


mysql_password = getpass.getpass(
    "Enter MySQL password: "
)


conn = mysql.connector.connect(
    host=DB_CONFIG["host"],
    port=DB_CONFIG["port"],
    user=DB_CONFIG["user"],
    password=mysql_password,
    database=DB_CONFIG["database"]
)


cursor = conn.cursor()


print(
    "MySQL connection: OK"
)


# ============================================================
# LOAD COUNTRY DIMENSION
# ============================================================

country_query = """
SELECT
    CountryKey,
    CountryCode,
    CountryName
FROM dim_country
"""


dim_country_mysql = pd.read_sql(
    country_query,
    conn
)


print(
    "\nMySQL DimCountry rows:",
    len(dim_country_mysql)
)


# ============================================================
# NORMALIZE DIM COUNTRY
# ============================================================

dim_country_mysql["CountryCode"] = (
    dim_country_mysql["CountryCode"]
    .astype(str)
    .str.upper()
    .str.strip()
)


# ============================================================
# IMPORTANT:
# USE NUMERIC COMTRADE CODES
# NOT reporterISO / partnerISO
# ============================================================

print(
    "\nConverting Comtrade numeric country codes to ISO-3..."
)


df["ReporterCountryCode"] = (
    df["reporterCode"]
    .apply(
        numeric_country_to_iso3
    )
)


df["PartnerCountryCode"] = (
    df["partnerCode"]
    .apply(
        numeric_country_to_iso3
    )
)


# ============================================================
# DISPLAY COUNTRY CONVERSION
# ============================================================

print(
    "\nReporter country conversion:"
)


print(
    df[
        [
            "reporterCode",
            "ReporterCountryCode"
        ]
    ]
    .drop_duplicates()
    .head(20)
    .to_string(index=False)
)


print(
    "\nPartner country conversion:"
)


print(
    df[
        [
            "partnerCode",
            "PartnerCountryCode"
        ]
    ]
    .drop_duplicates()
    .head(20)
    .to_string(index=False)
)


# ============================================================
# CHECK FAILED NUMERIC → ISO CONVERSION
# ============================================================

missing_reporter_iso = sorted(
    df.loc[
        df["ReporterCountryCode"].isna(),
        "reporterCode"
    ]
    .dropna()
    .unique()
    .tolist()
)


missing_partner_iso = sorted(
    df.loc[
        df["PartnerCountryCode"].isna(),
        "partnerCode"
    ]
    .dropna()
    .unique()
    .tolist()
)


print(
    "\nUnconverted reporter numeric codes:",
    missing_reporter_iso
)


print(
    "Unconverted partner numeric codes:",
    missing_partner_iso
)


if missing_reporter_iso:

    raise ValueError(
        "Some reporter numeric country codes "
        "could not be converted to ISO-3."
    )


if missing_partner_iso:

    raise ValueError(
        "Some partner numeric country codes "
        "could not be converted to ISO-3."
    )


# ============================================================
# COUNTRY LOOKUP
# ============================================================

country_lookup = dim_country_mysql[
    [
        "CountryKey",
        "CountryCode"
    ]
].copy()


country_lookup = country_lookup.drop_duplicates(
    subset=[
        "CountryCode"
    ]
)


# ============================================================
# MAP REPORTER COUNTRY
# ============================================================

reporter_lookup = country_lookup.copy()


reporter_lookup.rename(
    columns={
        "CountryKey":
            "ReporterCountryKey",

        "CountryCode":
            "ReporterCountryLookup"
    },
    inplace=True
)


df = df.merge(
    reporter_lookup,
    left_on="ReporterCountryCode",
    right_on="ReporterCountryLookup",
    how="left"
)


# ============================================================
# MAP PARTNER COUNTRY
# ============================================================

partner_lookup = country_lookup.copy()


partner_lookup.rename(
    columns={
        "CountryKey":
            "PartnerCountryKey",

        "CountryCode":
            "PartnerCountryLookup"
    },
    inplace=True
)


df = df.merge(
    partner_lookup,
    left_on="PartnerCountryCode",
    right_on="PartnerCountryLookup",
    how="left"
)


# ============================================================
# COUNTRY MAPPING VALIDATION
# ============================================================

missing_reporter_rows = df[
    df["ReporterCountryKey"].isna()
]


missing_partner_rows = df[
    df["PartnerCountryKey"].isna()
]


missing_reporter = sorted(
    missing_reporter_rows[
        "ReporterCountryCode"
    ]
    .dropna()
    .unique()
    .tolist()
)


missing_partner = sorted(
    missing_partner_rows[
        "PartnerCountryCode"
    ]
    .dropna()
    .unique()
    .tolist()
)


reporter_missing_count = int(
    df["ReporterCountryKey"]
    .isna()
    .sum()
)


partner_missing_count = int(
    df["PartnerCountryKey"]
    .isna()
    .sum()
)


print(
    "\nMissing reporter mappings:",
    missing_reporter
)


print(
    "Missing partner mappings:",
    missing_partner
)


print(
    "Rows with missing ReporterCountryKey:",
    reporter_missing_count
)


print(
    "Rows with missing PartnerCountryKey:",
    partner_missing_count
)


if reporter_missing_count > 0:

    raise ValueError(
        "Reporter country mapping failed."
    )


if partner_missing_count > 0:

    raise ValueError(
        "Partner country mapping failed."
    )


# ============================================================
# REMOVE TEMPORARY COUNTRY LOOKUP COLUMNS
# ============================================================

df.drop(
    columns=[
        "ReporterCountryLookup",
        "PartnerCountryLookup"
    ],
    inplace=True
)


# ============================================================
# COMMODITY CODE PREPARATION
# ============================================================

print(
    "\nPreparing commodity mapping..."
)


# Comtrade:
# 10 → Cereals
# 12 → Oil seeds
# 15 → Animal/vegetable fats
# etc.


df["ComtradeHSCode"] = (
    df["cmdCode"]
    .astype(str)
    .str.strip()
    .str.split(".")
    .str[0]
    .str.zfill(2)
)


# ============================================================
# DIM COMMODITY CODE PREPARATION
# ============================================================

dim_commodity["DimensionHSCode"] = (
    dim_commodity[
        "HSCode"
    ]
    .astype(str)
    .str.strip()
    .str.split(".")
    .str[0]
    .str.zfill(2)
)


# ============================================================
# DISPLAY COMMODITY CODES
# ============================================================

print(
    "\nComtrade commodity codes:"
)


print(
    sorted(
        df[
            "ComtradeHSCode"
        ]
        .unique()
        .tolist()
    )
)


print(
    "\nDimension commodity codes:"
)


print(
    sorted(
        dim_commodity[
            "DimensionHSCode"
        ]
        .unique()
        .tolist()
    )
)


# ============================================================
# COMMODITY LOOKUP
# ============================================================

commodity_lookup = dim_commodity[
    [
        "CommodityKey",
        "DimensionHSCode"
    ]
].copy()


commodity_lookup = (
    commodity_lookup
    .drop_duplicates(
        subset=[
            "DimensionHSCode"
        ]
    )
)


# ============================================================
# MAP COMMODITY
# ============================================================

df = df.merge(
    commodity_lookup,
    left_on="ComtradeHSCode",
    right_on="DimensionHSCode",
    how="left"
)


# ============================================================
# COMMODITY VALIDATION
# ============================================================

missing_commodity_count = int(
    df[
        "CommodityKey"
    ]
    .isna()
    .sum()
)


missing_commodities = sorted(
    df.loc[
        df["CommodityKey"].isna(),
        "ComtradeHSCode"
    ]
    .dropna()
    .unique()
    .tolist()
)


print(
    "\nRows with missing CommodityKey:",
    missing_commodity_count
)


print(
    "Missing commodity codes:",
    missing_commodities
)


if missing_commodity_count > 0:

    raise ValueError(
        "Commodity mapping failed."
    )


# ============================================================
# REMOVE TEMPORARY COMMODITY COLUMNS
# ============================================================

df.drop(
    columns=[
        "ComtradeHSCode",
        "DimensionHSCode"
    ],
    inplace=True
)


# ============================================================
# TRADE FLOW MAPPING
# ============================================================

print(
    "\nPreparing trade flow mapping..."
)


df["flowCode"] = (
    df["flowCode"]
    .astype(str)
    .str.upper()
    .str.strip()
)


dim_trade_flow["DimensionFlowCode"] = (
    dim_trade_flow[
        "FlowCode"
    ]
    .astype(str)
    .str.upper()
    .str.strip()
)


flow_lookup = dim_trade_flow[
    [
        "TradeFlowKey",
        "DimensionFlowCode"
    ]
].copy()


# ============================================================
# MAP TRADE FLOW
# ============================================================

df = df.merge(
    flow_lookup,
    left_on="flowCode",
    right_on="DimensionFlowCode",
    how="left"
)


# ============================================================
# FLOW VALIDATION
# ============================================================

missing_flow_count = int(
    df[
        "TradeFlowKey"
    ]
    .isna()
    .sum()
)


missing_flows = sorted(
    df.loc[
        df["TradeFlowKey"].isna(),
        "flowCode"
    ]
    .dropna()
    .unique()
    .tolist()
)


print(
    "Rows with missing TradeFlowKey:",
    missing_flow_count
)


print(
    "Missing flow codes:",
    missing_flows
)


if missing_flow_count > 0:

    raise ValueError(
        "Trade flow mapping failed."
    )


# ============================================================
# REMOVE TEMPORARY FLOW COLUMN
# ============================================================

df.drop(
    columns=[
        "DimensionFlowCode"
    ],
    inplace=True
)


# ============================================================
# DATE MAPPING
# ============================================================

print(
    "\nMapping dates..."
)


df["period"] = (
    df["period"]
    .astype(str)
    .str.strip()
)


df["TradeYear"] = (
    df["period"]
    .str[:4]
    .astype(int)
)


# Year-level trade data:
#
# 2022 → 20220101
# 2023 → 20230101
# 2024 → 20240101
# 2025 → 20250101


df["DateKey"] = (
    df["TradeYear"]
    .astype(str)
    + "0101"
).astype(int)


# ============================================================
# VALIDATE DATE KEYS
# ============================================================

date_query = """
SELECT DateKey
FROM dim_date
"""


dim_date_mysql = pd.read_sql(
    date_query,
    conn
)


valid_date_keys = set(
    dim_date_mysql[
        "DateKey"
    ]
    .astype(int)
    .tolist()
)


missing_dates = sorted(
    set(
        df[
            "DateKey"
        ]
        .astype(int)
        .tolist()
    )
    -
    valid_date_keys
)


print(
    "Missing DateKeys in MySQL:",
    missing_dates
)


if missing_dates:

    raise ValueError(
        "DateKey mapping failed."
    )


# ============================================================
# TRADE VALUE
# ============================================================

print(
    "\nProcessing TradeValueUSD..."
)


df["TradeValueUSD"] = pd.to_numeric(
    df[
        "primaryValue"
    ],
    errors="coerce"
)


# ============================================================
# VALIDATE TRADE VALUE
# ============================================================

null_trade_values = int(
    df[
        "TradeValueUSD"
    ]
    .isna()
    .sum()
)


print(
    "NULL TradeValueUSD:",
    null_trade_values
)


if null_trade_values > 0:

    raise ValueError(
        "TradeValueUSD contains NULL values."
    )


# ============================================================
# CREATE TRADE KEY
# ============================================================

df = df.reset_index(
    drop=True
)


df["TradeKey"] = (
    df.index + 1
).astype("int64")


# ============================================================
# CREATE FINAL FACT TRADE
# ============================================================

fact_trade = df[
    [
        "TradeKey",
        "DateKey",
        "ReporterCountryKey",
        "PartnerCountryKey",
        "CommodityKey",
        "TradeFlowKey",
        "TradeValueUSD"
    ]
].copy()


# ============================================================
# DATA TYPES
# ============================================================

fact_trade["TradeKey"] = (
    fact_trade[
        "TradeKey"
    ]
    .astype("int64")
)


fact_trade["DateKey"] = (
    fact_trade[
        "DateKey"
    ]
    .astype("int64")
)


fact_trade["ReporterCountryKey"] = (
    fact_trade[
        "ReporterCountryKey"
    ]
    .astype("int64")
)


fact_trade["PartnerCountryKey"] = (
    fact_trade[
        "PartnerCountryKey"
    ]
    .astype("int64")
)


fact_trade["CommodityKey"] = (
    fact_trade[
        "CommodityKey"
    ]
    .astype("int64")
)


fact_trade["TradeFlowKey"] = (
    fact_trade[
        "TradeFlowKey"
    ]
    .astype("int64")
)


fact_trade["TradeValueUSD"] = (
    fact_trade[
        "TradeValueUSD"
    ]
    .astype(float)
)


# ============================================================
# FACT VALIDATION
# ============================================================

print(
    "\n" + "=" * 70
)

print(
    "FACT TRADE VALIDATION"
)

print(
    "=" * 70
)


print(
    "Fact rows:",
    len(fact_trade)
)


print(
    "Unique TradeKeys:",
    fact_trade[
        "TradeKey"
    ].nunique()
)


print(
    "Unique DateKeys:",
    fact_trade[
        "DateKey"
    ].nunique()
)


print(
    "Unique Reporter countries:",
    fact_trade[
        "ReporterCountryKey"
    ].nunique()
)


print(
    "Unique Partner countries:",
    fact_trade[
        "PartnerCountryKey"
    ].nunique()
)


print(
    "Unique commodities:",
    fact_trade[
        "CommodityKey"
    ].nunique()
)


print(
    "Unique trade flows:",
    fact_trade[
        "TradeFlowKey"
    ].nunique()
)


# ============================================================
# DUPLICATE GRAIN CHECK
# ============================================================

duplicate_grain = (
    fact_trade
    .groupby(
        [
            "DateKey",
            "ReporterCountryKey",
            "PartnerCountryKey",
            "CommodityKey",
            "TradeFlowKey"
        ]
    )
    .size()
    .reset_index(
        name="Count"
    )
)


duplicate_grain = duplicate_grain[
    duplicate_grain[
        "Count"
    ] > 1
]


print(
    "Duplicate fact grain rows:",
    len(duplicate_grain)
)


if len(duplicate_grain) > 0:

    print(
        duplicate_grain.head(20)
    )

    raise ValueError(
        "Duplicate FactTrade grain detected."
    )


# ============================================================
# NULL CHECK
# ============================================================

null_counts = (
    fact_trade
    .isna()
    .sum()
)


print(
    "\nNULL counts:"
)


print(
    null_counts
)


if null_counts.sum() > 0:

    raise ValueError(
        "FactTrade contains NULL values."
    )


# ============================================================
# COUNTRY FOREIGN KEY VALIDATION
# ============================================================

valid_country_keys = set(
    dim_country_mysql[
        "CountryKey"
    ]
    .astype(int)
    .tolist()
)


fact_country_keys = (
    set(
        fact_trade[
            "ReporterCountryKey"
        ]
        .astype(int)
        .tolist()
    )
    |
    set(
        fact_trade[
            "PartnerCountryKey"
        ]
        .astype(int)
        .tolist()
    )
)


missing_country_keys = sorted(
    fact_country_keys
    -
    valid_country_keys
)


print(
    "Missing CountryKeys in MySQL:",
    missing_country_keys
)


if missing_country_keys:

    raise ValueError(
        "Country foreign key validation failed."
    )


# ============================================================
# COMMODITY FOREIGN KEY VALIDATION
# ============================================================

valid_commodity_keys = set(
    dim_commodity[
        "CommodityKey"
    ]
    .astype(int)
    .tolist()
)


missing_commodity_keys = sorted(
    set(
        fact_trade[
            "CommodityKey"
        ]
        .astype(int)
        .tolist()
    )
    -
    valid_commodity_keys
)


print(
    "Missing CommodityKeys:",
    missing_commodity_keys
)


if missing_commodity_keys:

    raise ValueError(
        "Commodity foreign key validation failed."
    )


# ============================================================
# TRADE FLOW FOREIGN KEY VALIDATION
# ============================================================

valid_flow_keys = set(
    dim_trade_flow[
        "TradeFlowKey"
    ]
    .astype(int)
    .tolist()
)


missing_flow_keys = sorted(
    set(
        fact_trade[
            "TradeFlowKey"
        ]
        .astype(int)
        .tolist()
    )
    -
    valid_flow_keys
)


print(
    "Missing TradeFlowKeys:",
    missing_flow_keys
)


if missing_flow_keys:

    raise ValueError(
        "Trade flow foreign key validation failed."
    )


# ============================================================
# SUMMARY
# ============================================================

print(
    "\n" + "=" * 70
)

print(
    "FACT TRADE SUMMARY"
)

print(
    "=" * 70
)


trade_years = sorted(
    fact_trade[
        "DateKey"
    ]
    .astype(str)
    .str[:4]
    .unique()
    .tolist()
)


print(
    "Trade years:",
    trade_years
)


print(
    "Reporter countries:",
    fact_trade[
        "ReporterCountryKey"
    ].nunique()
)


print(
    "Partner countries:",
    fact_trade[
        "PartnerCountryKey"
    ].nunique()
)


print(
    "Commodities:",
    fact_trade[
        "CommodityKey"
    ].nunique()
)


print(
    "Trade flows:",
    fact_trade[
        "TradeFlowKey"
    ].nunique()
)


total_trade_value = (
    fact_trade[
        "TradeValueUSD"
    ]
    .sum()
)


print(
    "Total Trade Value USD:",
    f"{total_trade_value:,.2f}"
)


# ============================================================
# SAVE FACT TRADE
# ============================================================

print(
    "\nSaving FactTrade..."
)


fact_trade.to_csv(
    OUTPUT_FILE,
    index=False
)


print(
    "Output:",
    OUTPUT_FILE
)


print(
    "File size:",
    f"{os.path.getsize(OUTPUT_FILE) / (1024 * 1024):.2f} MB"
)


# ============================================================
# FINAL VALIDATION
# ============================================================

print(
    "\n" + "=" * 70
)

print(
    "FINAL VALIDATION"
)

print(
    "=" * 70
)


checks = {

    "Rows > 0":
        len(fact_trade) > 0,

    "Expected 1719 rows":
        len(fact_trade) == 1719,

    "Unique TradeKeys":
        fact_trade[
            "TradeKey"
        ].nunique()
        == len(fact_trade),

    "No duplicate grain":
        len(duplicate_grain) == 0,

    "No NULL values":
        fact_trade.isna().sum().sum() == 0,

    "Countries mapped":
        len(missing_country_keys) == 0,

    "Commodities mapped":
        len(missing_commodity_keys) == 0,

    "Trade flows mapped":
        len(missing_flow_keys) == 0,

    "Correct years":
        set(
            fact_trade[
                "DateKey"
            ]
            .astype(str)
            .str[:4]
        )
        == {
            "2022",
            "2023",
            "2024",
            "2025"
        }
}


all_pass = True


for check_name, result in checks.items():

    status = (
        "PASS"
        if result
        else
        "FAIL"
    )

    print(
        f"{check_name:<30} : {status}"
    )

    if not result:

        all_pass = False


# ============================================================
# CLOSE MYSQL
# ============================================================

cursor.close()

conn.close()


# ============================================================
# FINAL STATUS
# ============================================================

print(
    "\n" + "=" * 70
)


if all_pass:

    print(
        "STATUS: PASS"
    )

else:

    print(
        "STATUS: FAIL"
    )

    raise SystemExit(
        "FactTrade validation failed."
    )


print(
    "=" * 70
)