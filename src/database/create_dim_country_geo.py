
from pathlib import Path

import pandas as pd
import mysql.connector


# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "country_geography_match.csv"
)

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": input("Enter MySQL password: "),
    "database": "maritime_intelligence",
}


# ============================================================
# LOAD AND VALIDATE DATA
# ============================================================

if not INPUT_PATH.exists():
    raise FileNotFoundError(
        f"Validated geography file not found: {INPUT_PATH}"
    )

df = pd.read_csv(INPUT_PATH)

required_columns = {
    "CountryKey",
    "CountryCode",
    "CountryName",
    "Latitude",
    "Longitude",
    "MatchStatus",
}

missing = required_columns - set(df.columns)

if missing:
    raise ValueError(
        f"Missing required columns: {sorted(missing)}"
    )

df = df[df["MatchStatus"] == "Matched"].copy()

df["CountryKey"] = pd.to_numeric(
    df["CountryKey"], errors="raise"
).astype(int)

df["Latitude"] = pd.to_numeric(
    df["Latitude"], errors="coerce"
)

df["Longitude"] = pd.to_numeric(
    df["Longitude"], errors="coerce"
)

# Exclude the UNKNOWN dimension row and invalid coordinates.
df = df[
    df["CountryCode"].notna()
    & (df["CountryCode"] != "UNKNOWN")
    & df["Latitude"].between(-90, 90)
    & df["Longitude"].between(-180, 180)
].copy()

# One row per CountryKey.
df = df.drop_duplicates(
    subset=["CountryKey"],
    keep="first",
)

if df.empty:
    raise ValueError("No valid country geography rows to load.")


# ============================================================
# CREATE TABLE AND LOAD DATA
# ============================================================

connection = None
cursor = None

try:
    print("\nConnecting to MySQL...")
    connection = mysql.connector.connect(**DB_CONFIG)
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS dim_country_geo (
            CountryKey INT NOT NULL PRIMARY KEY,
            CountryCode VARCHAR(10) NOT NULL,
            CountryName VARCHAR(255) NOT NULL,
            Latitude DECIMAL(10, 6) NOT NULL,
            Longitude DECIMAL(10, 6) NOT NULL,
            CONSTRAINT fk_country_geo_country
                FOREIGN KEY (CountryKey)
                REFERENCES dim_country (CountryKey)
        )
    """)

    # Replace existing rows so rerunning the script is safe.
    cursor.execute("DELETE FROM dim_country_geo")

    insert_sql = """
        INSERT INTO dim_country_geo
        (
            CountryKey,
            CountryCode,
            CountryName,
            Latitude,
            Longitude
        )
        VALUES (%s, %s, %s, %s, %s)
    """

    rows = [
        (
            int(row.CountryKey),
            str(row.CountryCode),
            str(row.CountryName),
            float(row.Latitude),
            float(row.Longitude),
        )
        for row in df.itertuples(index=False)
    ]

    cursor.executemany(insert_sql, rows)
    connection.commit()

    cursor.execute("SELECT COUNT(*) FROM dim_country_geo")
    loaded_count = cursor.fetchone()[0]

    print("\nCountry geography table created successfully.")
    print(f"Rows loaded: {loaded_count}")
    print("Table: maritime_intelligence.dim_country_geo")

except Exception:
    if connection and connection.is_connected():
        connection.rollback()
    raise

finally:
    if cursor:
        cursor.close()
    if connection and connection.is_connected():
        connection.close()
