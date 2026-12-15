import pandas as pd
import mysql.connector
import os
import time

# ============================================================
# CONFIG
# ============================================================

CSV_FILE = r"data/processed/weather_ocean/fact_weather_ocean.csv"

MYSQL_HOST = "localhost"
MYSQL_USER = "root"
MYSQL_DATABASE = "maritime_intelligence"

BATCH_SIZE = 10000


# ============================================================
# HEADER
# ============================================================

print("=" * 70)
print("LOADING FACT WEATHER OCEAN INTO MYSQL")
print("=" * 70)


# ============================================================
# CHECK CSV
# ============================================================

if not os.path.exists(CSV_FILE):
    raise FileNotFoundError(
        f"CSV not found: {CSV_FILE}"
    )

file_size_mb = (
    os.path.getsize(CSV_FILE)
    / (1024 * 1024)
)

print(
    f"CSV file size : {file_size_mb:.2f} MB"
)


# ============================================================
# MYSQL CONNECTION
# ============================================================

password = input(
    "Enter MySQL root password: "
)

conn = mysql.connector.connect(
    host=MYSQL_HOST,
    user=MYSQL_USER,
    password=password,
    database=MYSQL_DATABASE
)

cursor = conn.cursor()

print(
    "MySQL connection successful."
)


# ============================================================
# CHECK TABLE
# ============================================================

cursor.execute(
    """
    SELECT COUNT(*)
    FROM fact_weather_ocean
    """
)

existing_rows = cursor.fetchone()[0]

print(
    f"Existing rows : {existing_rows:,}"
)

if existing_rows > 0:

    cursor.close()
    conn.close()

    raise ValueError(
        "fact_weather_ocean already contains data. "
        "Loader stopped to prevent duplicate loading."
    )


# ============================================================
# INSERT QUERY
# ============================================================

insert_sql = """
INSERT INTO fact_weather_ocean (
    DateKey,
    LocationKey,
    CurrentSpeedMean,
    CurrentSpeedMax,
    EastwardCurrentMean,
    NorthwardCurrentMean,
    EastwardCurrentMax,
    NorthwardCurrentMax
)
VALUES (
    %s, %s, %s, %s,
    %s, %s, %s, %s
)
"""


# ============================================================
# LOAD CSV IN CHUNKS
# ============================================================

start_time = time.time()

total_loaded = 0

print()
print("Starting batch loading...")
print(
    f"Batch size : {BATCH_SIZE:,}"
)

for chunk_number, df in enumerate(
    pd.read_csv(
        CSV_FILE,
        chunksize=BATCH_SIZE
    ),
    start=1
):

    # --------------------------------------------------------
    # Ensure integer keys
    # --------------------------------------------------------

    df["DateKey"] = df[
        "DateKey"
    ].astype(int)

    df["LocationKey"] = df[
        "LocationKey"
    ].astype(int)

    # --------------------------------------------------------
    # Convert rows
    # --------------------------------------------------------

    rows = list(
        df[
            [
                "DateKey",
                "LocationKey",
                "CurrentSpeedMean",
                "CurrentSpeedMax",
                "EastwardCurrentMean",
                "NorthwardCurrentMean",
                "EastwardCurrentMax",
                "NorthwardCurrentMax",
            ]
        ].itertuples(
            index=False,
            name=None
        )
    )

    # --------------------------------------------------------
    # Insert
    # --------------------------------------------------------

    cursor.executemany(
        insert_sql,
        rows
    )

    conn.commit()

    total_loaded += len(rows)

    elapsed = (
        time.time() - start_time
    )

    print(
        f"Chunk {chunk_number:04d} | "
        f"Rows: {len(rows):,} | "
        f"Total: {total_loaded:,} | "
        f"Elapsed: {elapsed / 60:.2f} min"
    )


# ============================================================
# MYSQL VALIDATION
# ============================================================

print()
print("=" * 70)
print("MYSQL VALIDATION")
print("=" * 70)

cursor.execute(
    """
    SELECT COUNT(*)
    FROM fact_weather_ocean
    """
)

mysql_rows = cursor.fetchone()[0]

print(
    f"MySQL rows : {mysql_rows:,}"
)


# Unique Location-Date
cursor.execute(
    """
    SELECT
        COUNT(*) -
        COUNT(DISTINCT LocationKey, DateKey)
    FROM fact_weather_ocean
    """
)

duplicate_pairs = cursor.fetchone()[0]

print(
    f"Duplicate Location-Date pairs : "
    f"{duplicate_pairs}"
)


# Date range
cursor.execute(
    """
    SELECT
        MIN(DateKey),
        MAX(DateKey)
    FROM fact_weather_ocean
    """
)

min_date, max_date = cursor.fetchone()

print(
    f"Date range : "
    f"{min_date} -> {max_date}"
)


# Unique locations
cursor.execute(
    """
    SELECT COUNT(DISTINCT LocationKey)
    FROM fact_weather_ocean
    """
)

unique_locations = cursor.fetchone()[0]

print(
    f"Unique locations : "
    f"{unique_locations:,}"
)


# Orphan DateKeys
cursor.execute(
    """
    SELECT COUNT(*)
    FROM fact_weather_ocean f
    LEFT JOIN dim_date d
        ON f.DateKey = d.DateKey
    WHERE d.DateKey IS NULL
    """
)

orphan_dates = cursor.fetchone()[0]

print(
    f"Orphan DateKeys : "
    f"{orphan_dates}"
)


# Orphan LocationKeys
cursor.execute(
    """
    SELECT COUNT(*)
    FROM fact_weather_ocean f
    LEFT JOIN dim_location l
        ON f.LocationKey = l.LocationKey
    WHERE l.LocationKey IS NULL
    """
)

orphan_locations = cursor.fetchone()[0]

print(
    f"Orphan LocationKeys : "
    f"{orphan_locations}"
)


# NULL measurements
cursor.execute(
    """
    SELECT
        SUM(
            CurrentSpeedMean IS NULL
            OR CurrentSpeedMax IS NULL
            OR EastwardCurrentMean IS NULL
            OR NorthwardCurrentMean IS NULL
            OR EastwardCurrentMax IS NULL
            OR NorthwardCurrentMax IS NULL
        )
    FROM fact_weather_ocean
    """
)

null_rows = cursor.fetchone()[0]

print(
    f"Rows with NULL measurements : "
    f"{null_rows}"
)


# ============================================================
# FINAL CHECK
# ============================================================

EXPECTED_ROWS = 1_461_000

print()
print("=" * 70)

if (
    mysql_rows == EXPECTED_ROWS
    and duplicate_pairs == 0
    and unique_locations == 1000
    and orphan_dates == 0
    and orphan_locations == 0
    and null_rows == 0
    and min_date == 20220101
    and max_date == 20251231
):

    print(
        "PASS — FACT WEATHER OCEAN "
        "LOADED SUCCESSFULLY INTO MYSQL."
    )

else:

    print(
        "FAIL — MYSQL VALIDATION FAILED."
    )

    raise ValueError(
        "FactWeatherOcean validation failed."
    )


# ============================================================
# CLOSE
# ============================================================

cursor.close()
conn.close()

elapsed_total = (
    time.time() - start_time
)

print(
    f"Total loading time : "
    f"{elapsed_total / 60:.2f} minutes"
)

print("=" * 70)