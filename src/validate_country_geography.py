
from pathlib import Path

import pandas as pd
import mysql.connector


# ============================================================
# PATH CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

GEOGRAPHY_PATH = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "country_centroids.csv"
)

OUTPUT_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "country_geography_match.csv"
)


# ============================================================
# MYSQL CONFIGURATION
# Reuses the configuration from load_dimensions.py
# ============================================================

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": input("Enter MySQL password: "),
    "database": "maritime_intelligence",
}


# ============================================================
# VALIDATE INPUT FILE
# ============================================================

if not GEOGRAPHY_PATH.exists():
    raise FileNotFoundError(
        f"Country geography file not found:\n{GEOGRAPHY_PATH}\n"
        "Run prepare_country_geography.py first."
    )


# ============================================================
# LOAD COUNTRIES FROM MYSQL
# ============================================================

connection = None

try:
    print("\nConnecting to MySQL...")

    connection = mysql.connector.connect(**DB_CONFIG)

    print("MySQL connection: SUCCESS")

    query = """
        SELECT
            CountryKey,
            CountryCode,
            CountryName
        FROM dim_country
    """

    countries = pd.read_sql(query, connection)

finally:
    if connection is not None and connection.is_connected():
        connection.close()


# ============================================================
# LOAD COUNTRY GEOGRAPHY
# ============================================================

geography = pd.read_csv(
    GEOGRAPHY_PATH,
    dtype={"CountryCode": "string"},
)

required_columns = {
    "CountryCode",
    "Latitude",
    "Longitude",
}

missing_columns = required_columns - set(geography.columns)

if missing_columns:
    raise ValueError(
        f"Missing columns in country_centroids.csv: "
        f"{sorted(missing_columns)}"
    )


# ============================================================
# NORMALIZE COUNTRY CODES
# ============================================================

def normalize_code(series):
    return (
        series.astype("string")
        .str.strip()
        .str.upper()
    )


countries["CountryCode"] = normalize_code(
    countries["CountryCode"]
)

geography["CountryCode"] = normalize_code(
    geography["CountryCode"]
)

# Remove unusable geography codes.
invalid_codes = {"", "-99", "NAN", "NONE", "NULL"}

geography = geography[
    geography["CountryCode"].notna()
    & ~geography["CountryCode"].isin(invalid_codes)
].copy()

# Ensure one geography record per country code.
geography = geography.drop_duplicates(
    subset=["CountryCode"],
    keep="first",
)

# Validate coordinates.
geography["Latitude"] = pd.to_numeric(
    geography["Latitude"],
    errors="coerce",
)

geography["Longitude"] = pd.to_numeric(
    geography["Longitude"],
    errors="coerce",
)

geography = geography[
    geography["Latitude"].between(-90, 90)
    & geography["Longitude"].between(-180, 180)
].copy()


# ============================================================
# MATCH WITH dim_country
# ============================================================

matched = countries.merge(
    geography[
        ["CountryCode", "Latitude", "Longitude"]
    ],
    on="CountryCode",
    how="left",
    indicator=True,
    validate="many_to_one",
)

matched["MatchStatus"] = matched["_merge"].map(
    {
        "both": "Matched",
        "left_only": "Unmatched",
    }
)

matched.drop(columns=["_merge"], inplace=True)


# ============================================================
# SAVE RESULTS
# ============================================================

OUTPUT_PATH.parent.mkdir(
    parents=True,
    exist_ok=True,
)

matched.to_csv(
    OUTPUT_PATH,
    index=False,
)


# ============================================================
# REPORT RESULTS
# ============================================================

unknown_codes = {"", "UNKNOWN", "UNK", "N/A", "NAN", "NONE"}

real_countries = matched[
    matched["CountryCode"].notna()
    & ~matched["CountryCode"].isin(unknown_codes)
]

matched_count = (
    real_countries["MatchStatus"] == "Matched"
).sum()

unmatched = real_countries[
    real_countries["MatchStatus"] == "Unmatched"
]

print("\n" + "=" * 60)
print("COUNTRY GEOGRAPHY VALIDATION")
print("=" * 60)

print(f"Database dimension rows: {len(countries)}")
print(f"Geography records:       {len(geography)}")
print(f"Real countries checked:  {len(real_countries)}")
print(f"Matched countries:       {matched_count}")
print(f"Unmatched countries:     {len(unmatched)}")

print(f"\nResults saved to:\n{OUTPUT_PATH}")

if not unmatched.empty:
    print("\nUnmatched country codes:")
    print(
        unmatched[
            ["CountryKey", "CountryCode", "CountryName"]
        ].to_string(index=False)
    )
else:
    print("\nAll recognized country codes matched.")

print("\nValidation complete.")
