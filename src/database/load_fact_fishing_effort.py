import pandas as pd
import mysql.connector

from pathlib import Path
from getpass import getpass
from decimal import Decimal, ROUND_HALF_UP
import time


# ============================================================
# CONFIGURATION
# ============================================================

CSV_FILE = Path(
    "data/processed/gfw/fishing_effort/fact_fishing_effort.csv"
)

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "database": "maritime_intelligence"
}

BATCH_SIZE = 5000

UNKNOWN_COUNTRY_KEY = 0
UNKNOWN_GEAR_KEY = 0

EXPECTED_MIN_DATE = 20220101
EXPECTED_MAX_DATE = 20251201

MYSQL_DECIMAL_PLACES = Decimal("0.01")


# ============================================================
# HELPER
# ============================================================

def to_mysql_decimal(value):
    """
    Convert a numeric value to exactly 2 decimal places,
    matching MySQL DECIMAL(14,2).
    """
    return Decimal(
        str(value)
    ).quantize(
        MYSQL_DECIMAL_PLACES,
        rounding=ROUND_HALF_UP
    )


# ============================================================
# START
# ============================================================

print("=" * 70)
print("FACT FISHING EFFORT → MYSQL")
print("=" * 70)


# ============================================================
# CHECK INPUT
# ============================================================

if not CSV_FILE.exists():
    raise SystemExit(
        f"ERROR: Input CSV file not found:\n{CSV_FILE}"
    )

print(f"Input file: {CSV_FILE}")


# ============================================================
# LOAD CSV
# ============================================================

try:
    df = pd.read_csv(CSV_FILE)

except Exception as e:
    raise SystemExit(
        f"ERROR: Could not read CSV:\n{e}"
    )

print(f"CSV rows: {len(df):,}")


# ============================================================
# REQUIRED COLUMNS
# ============================================================

required_columns = [
    "DateKey",
    "FlagCode",
    "GearType",
    "FishingHours",
    "FishingVessels"
]

missing_columns = [
    column
    for column in required_columns
    if column not in df.columns
]

if missing_columns:
    raise SystemExit(
        f"ERROR: Missing required columns: "
        f"{missing_columns}"
    )


# ============================================================
# NORMALIZE SOURCE DATA
# ============================================================

print()
print("Normalizing source data...")


df["DateKey"] = pd.to_numeric(
    df["DateKey"],
    errors="coerce"
)

df["FlagCode"] = (
    df["FlagCode"]
    .fillna("UNKNOWN")
    .astype(str)
    .str.strip()
    .str.upper()
)

df["GearType"] = (
    df["GearType"]
    .fillna("UNKNOWN")
    .astype(str)
    .str.strip()
    .str.upper()
)

df["FishingHours"] = pd.to_numeric(
    df["FishingHours"],
    errors="coerce"
)

df["FishingVessels"] = pd.to_numeric(
    df["FishingVessels"],
    errors="coerce"
)


# ============================================================
# SOURCE VALIDATION
# ============================================================

print()
print("=" * 70)
print("SOURCE DATA VALIDATION")
print("=" * 70)


invalid_date = df["DateKey"].isna().sum()
invalid_hours = df["FishingHours"].isna().sum()
invalid_vessels = df["FishingVessels"].isna().sum()

print(
    f"Invalid DateKeys       : {invalid_date:,}"
)

print(
    f"Invalid FishingHours   : {invalid_hours:,}"
)

print(
    f"Invalid FishingVessels : {invalid_vessels:,}"
)


if (
    invalid_date > 0
    or invalid_hours > 0
    or invalid_vessels > 0
):
    raise SystemExit(
        "ERROR: Invalid numeric values detected."
    )


df["DateKey"] = df["DateKey"].astype(int)


# ============================================================
# NEGATIVE VALUES
# ============================================================

negative_hours = (
    df["FishingHours"] < 0
).sum()

negative_vessels = (
    df["FishingVessels"] < 0
).sum()

print(
    f"Negative FishingHours  : {negative_hours:,}"
)

print(
    f"Negative FishingVessels: {negative_vessels:,}"
)


if negative_hours > 0 or negative_vessels > 0:
    raise SystemExit(
        "ERROR: Negative fishing values detected."
    )


# ============================================================
# FISHING VESSELS INTEGER CHECK
# ============================================================

non_integer_vessels = (
    df["FishingVessels"] % 1 != 0
).sum()

print(
    f"Non-integer FishingVessels: "
    f"{non_integer_vessels:,}"
)


if non_integer_vessels > 0:
    raise SystemExit(
        "ERROR: FishingVessels contains "
        "non-integer values."
    )


df["FishingVessels"] = (
    df["FishingVessels"]
    .astype(int)
)


# ============================================================
# DATE RANGE
# ============================================================

invalid_dates = df[
    ~df["DateKey"].between(
        EXPECTED_MIN_DATE,
        EXPECTED_MAX_DATE
    )
]

print(
    f"Rows outside expected date range: "
    f"{len(invalid_dates):,}"
)


if len(invalid_dates) > 0:
    raise SystemExit(
        "ERROR: DateKey outside expected "
        "2022–2025 range."
    )


# ============================================================
# SOURCE GRAIN
# ============================================================

duplicate_source_keys = (
    df.duplicated(
        subset=[
            "DateKey",
            "FlagCode",
            "GearType"
        ]
    ).sum()
)

print(
    f"Duplicate source grain rows: "
    f"{duplicate_source_keys:,}"
)


if duplicate_source_keys > 0:
    raise SystemExit(
        "ERROR: Duplicate source fact grain detected."
    )


# ============================================================
# MYSQL CONNECTION
# ============================================================

print()
print("Connecting to MySQL...")

password = getpass(
    "Enter MySQL password: "
)

try:

    conn = mysql.connector.connect(
        host=DB_CONFIG["host"],
        user=DB_CONFIG["user"],
        password=password,
        database=DB_CONFIG["database"]
    )

except mysql.connector.Error as e:

    raise SystemExit(
        f"ERROR: MySQL connection failed:\n{e}"
    )

cursor = conn.cursor()

print(
    "MySQL connection successful."
)


# ============================================================
# COUNTRY DIMENSION
# ============================================================

print()
print("=" * 70)
print("LOADING DIMENSION MAPPINGS")
print("=" * 70)


cursor.execute("""
    SELECT
        CountryKey,
        CountryCode
    FROM dim_country
""")

country_rows = cursor.fetchall()

country_map = {
    str(code).strip().upper(): int(key)
    for key, code in country_rows
}

print(
    f"Country dimension rows: "
    f"{len(country_map):,}"
)


# ============================================================
# GEAR DIMENSION
# ============================================================

cursor.execute("""
    SELECT
        GearTypeKey,
        GearType
    FROM dim_gear_type
""")

gear_rows = cursor.fetchall()

gear_map = {
    str(gear).strip().upper(): int(key)
    for key, gear in gear_rows
}

print(
    f"Gear dimension rows: "
    f"{len(gear_map):,}"
)


# ============================================================
# VERIFY UNKNOWN MEMBERS
# ============================================================

country_keys = {
    int(row[0])
    for row in country_rows
}

gear_keys = {
    int(row[0])
    for row in gear_rows
}


if UNKNOWN_COUNTRY_KEY not in country_keys:

    conn.close()

    raise SystemExit(
        "ERROR: CountryKey 0 (UNKNOWN) "
        "does not exist."
    )


if UNKNOWN_GEAR_KEY not in gear_keys:

    conn.close()

    raise SystemExit(
        "ERROR: GearTypeKey 0 (UNKNOWN) "
        "does not exist."
    )


# ============================================================
# COUNTRY MAPPING
# ============================================================

df["CountryKey"] = (
    df["FlagCode"]
    .map(country_map)
)

unmapped_country_mask = (
    df["CountryKey"].isna()
)

unmapped_countries = sorted(
    df.loc[
        unmapped_country_mask,
        "FlagCode"
    ].unique()
)

unmapped_country_rows = int(
    unmapped_country_mask.sum()
)

print()
print(
    f"Unmapped country codes : "
    f"{len(unmapped_countries):,}"
)

print(
    f"Rows using UNKNOWN country: "
    f"{unmapped_country_rows:,}"
)

if unmapped_countries:
    print(
        "Country examples:",
        unmapped_countries[:20]
    )


# ============================================================
# GEAR MAPPING
# ============================================================

df["GearTypeKey"] = (
    df["GearType"]
    .map(gear_map)
)

unmapped_gear_mask = (
    df["GearTypeKey"].isna()
)

unmapped_gears = sorted(
    df.loc[
        unmapped_gear_mask,
        "GearType"
    ].unique()
)

unmapped_gear_rows = int(
    unmapped_gear_mask.sum()
)

print(
    f"Unmapped gear types   : "
    f"{len(unmapped_gears):,}"
)

print(
    f"Rows using UNKNOWN gear: "
    f"{unmapped_gear_rows:,}"
)

if unmapped_gears:
    print(
        "Gear examples:",
        unmapped_gears
    )


# ============================================================
# UNKNOWN FALLBACK
# ============================================================

df["CountryKey"] = (
    df["CountryKey"]
    .fillna(UNKNOWN_COUNTRY_KEY)
    .astype(int)
)

df["GearTypeKey"] = (
    df["GearTypeKey"]
    .fillna(UNKNOWN_GEAR_KEY)
    .astype(int)
)


# ============================================================
# MAPPING VALIDATION
# ============================================================

print()
print("=" * 70)
print("MAPPING VALIDATION")
print("=" * 70)

print(
    f"Rows to load          : "
    f"{len(df):,}"
)

print(
    f"Unique DateKeys       : "
    f"{df['DateKey'].nunique():,}"
)

print(
    f"Unique CountryKeys    : "
    f"{df['CountryKey'].nunique():,}"
)

print(
    f"Unique GearTypeKeys   : "
    f"{df['GearTypeKey'].nunique():,}"
)

print(
    f"NULL CountryKeys      : "
    f"{df['CountryKey'].isna().sum():,}"
)

print(
    f"NULL GearTypeKeys     : "
    f"{df['GearTypeKey'].isna().sum():,}"
)


if (
    df["CountryKey"].isna().any()
    or df["GearTypeKey"].isna().any()
):

    conn.close()

    raise SystemExit(
        "ERROR: NULL dimension keys remain."
    )


# ============================================================
# DATE DIMENSION VALIDATION
# ============================================================

date_values = tuple(
    int(value)
    for value in df["DateKey"].unique()
)

placeholders = ",".join(
    ["%s"] * len(date_values)
)

cursor.execute(
    f"""
    SELECT DateKey
    FROM dim_date
    WHERE DateKey IN ({placeholders})
    """,
    date_values
)

existing_dates = {
    int(row[0])
    for row in cursor.fetchall()
}

missing_dates = sorted(
    set(date_values)
    - existing_dates
)

print()
print(
    f"Missing DateKeys in dim_date: "
    f"{len(missing_dates):,}"
)


if missing_dates:

    conn.close()

    raise SystemExit(
        f"ERROR: Missing DateKeys: "
        f"{missing_dates}"
    )


# ============================================================
# CHECK FACT TABLE
# ============================================================

cursor.execute("""
    SELECT COUNT(*)
    FROM fact_fishing_effort
""")

existing_rows = cursor.fetchone()[0]

print()
print(
    f"Existing MySQL rows: "
    f"{existing_rows:,}"
)


# ============================================================
# LOAD ONLY IF TABLE IS EMPTY
# ============================================================

total_rows = len(df)

if existing_rows == 0:

    print()
    print("=" * 70)
    print("LOADING DATA")
    print("=" * 70)

    insert_sql = """
        INSERT INTO fact_fishing_effort (
            DateKey,
            CountryKey,
            GearTypeKey,
            FishingHours,
            FishingVessels
        )
        VALUES (%s, %s, %s, %s, %s)
    """

    start_time = time.time()

    try:

        for start in range(
            0,
            total_rows,
            BATCH_SIZE
        ):

            end = min(
                start + BATCH_SIZE,
                total_rows
            )

            batch = df.iloc[start:end]

            values = []

            for row in batch.itertuples(
                index=False
            ):

                fishing_hours = (
                    to_mysql_decimal(
                        row.FishingHours
                    )
                )

                values.append(
                    (
                        int(row.DateKey),
                        int(row.CountryKey),
                        int(row.GearTypeKey),
                        fishing_hours,
                        int(row.FishingVessels)
                    )
                )

            cursor.executemany(
                insert_sql,
                values
            )

            print(
                f"Prepared "
                f"{end:,} / "
                f"{total_rows:,}"
            )

        conn.commit()

        elapsed = (
            time.time()
            - start_time
        )

        print()
        print(
            "All batches inserted successfully."
        )

        print(
            "Transaction committed."
        )

    except Exception as e:

        conn.rollback()

        print()
        print("=" * 70)
        print("ERROR DURING MYSQL LOAD")
        print("=" * 70)

        print(e)

        print(
            "Transaction rolled back."
        )

        cursor.close()
        conn.close()

        raise SystemExit(
            "FACT FISHING EFFORT LOAD FAILED."
        )

else:

    print()
    print("=" * 70)
    print("VALIDATION-ONLY MODE")
    print("=" * 70)

    if existing_rows != total_rows:

        cursor.close()
        conn.close()

        raise SystemExit(
            f"ERROR: MySQL contains "
            f"{existing_rows:,} rows but CSV contains "
            f"{total_rows:,} rows."
        )

    print(
        "Existing fact row count matches CSV."
    )

    elapsed = 0


# ============================================================
# MYSQL ROW COUNT
# ============================================================

print()
print("=" * 70)
print("MYSQL VALIDATION")
print("=" * 70)

cursor.execute("""
    SELECT COUNT(*)
    FROM fact_fishing_effort
""")

mysql_rows = cursor.fetchone()[0]

print(
    f"MySQL rows: {mysql_rows:,}"
)

print(
    f"CSV rows   : {total_rows:,}"
)


# ============================================================
# DUPLICATE FACT GRAIN
# ============================================================

cursor.execute("""
    SELECT COUNT(*)
    FROM (
        SELECT
            DateKey,
            CountryKey,
            GearTypeKey,
            COUNT(*) AS cnt
        FROM fact_fishing_effort
        GROUP BY
            DateKey,
            CountryKey,
            GearTypeKey
        HAVING COUNT(*) > 1
    ) AS duplicate_groups
""")

duplicate_groups = (
    cursor.fetchone()[0]
)

print(
    f"Duplicate fact groups: "
    f"{duplicate_groups:,}"
)


# ============================================================
# ORPHAN DATE KEYS
# ============================================================

cursor.execute("""
    SELECT COUNT(*)
    FROM fact_fishing_effort f
    LEFT JOIN dim_date d
        ON f.DateKey = d.DateKey
    WHERE d.DateKey IS NULL
""")

orphan_dates = cursor.fetchone()[0]

print(
    f"Orphan DateKeys    : "
    f"{orphan_dates:,}"
)


# ============================================================
# ORPHAN COUNTRY KEYS
# ============================================================

cursor.execute("""
    SELECT COUNT(*)
    FROM fact_fishing_effort f
    LEFT JOIN dim_country c
        ON f.CountryKey = c.CountryKey
    WHERE c.CountryKey IS NULL
""")

orphan_countries = (
    cursor.fetchone()[0]
)

print(
    f"Orphan CountryKeys : "
    f"{orphan_countries:,}"
)


# ============================================================
# ORPHAN GEAR KEYS
# ============================================================

cursor.execute("""
    SELECT COUNT(*)
    FROM fact_fishing_effort f
    LEFT JOIN dim_gear_type g
        ON f.GearTypeKey = g.GearTypeKey
    WHERE g.GearTypeKey IS NULL
""")

orphan_gears = (
    cursor.fetchone()[0]
)

print(
    f"Orphan GearTypeKeys: "
    f"{orphan_gears:,}"
)


# ============================================================
# NULL VALIDATION
# ============================================================

cursor.execute("""
    SELECT
        SUM(
            CASE
                WHEN DateKey IS NULL
                THEN 1
                ELSE 0
            END
        ),

        SUM(
            CASE
                WHEN CountryKey IS NULL
                THEN 1
                ELSE 0
            END
        ),

        SUM(
            CASE
                WHEN GearTypeKey IS NULL
                THEN 1
                ELSE 0
            END
        ),

        SUM(
            CASE
                WHEN FishingHours IS NULL
                THEN 1
                ELSE 0
            END
        ),

        SUM(
            CASE
                WHEN FishingVessels IS NULL
                THEN 1
                ELSE 0
            END
        )

    FROM fact_fishing_effort
""")

(
    null_dates,
    null_countries,
    null_gears,
    null_hours,
    null_vessels
) = cursor.fetchone()

print()
print(
    f"NULL DateKeys      : "
    f"{null_dates:,}"
)

print(
    f"NULL CountryKeys   : "
    f"{null_countries:,}"
)

print(
    f"NULL GearTypeKeys  : "
    f"{null_gears:,}"
)

print(
    f"NULL FishingHours  : "
    f"{null_hours:,}"
)

print(
    f"NULL FishingVessels: "
    f"{null_vessels:,}"
)


# ============================================================
# MYSQL VALUE TOTALS
# ============================================================

cursor.execute("""
    SELECT
        MIN(DateKey),
        MAX(DateKey),
        SUM(FishingHours),
        SUM(FishingVessels)
    FROM fact_fishing_effort
""")

(
    min_date,
    max_date,
    mysql_total_hours,
    mysql_total_vessels
) = cursor.fetchone()

mysql_total_hours = Decimal(
    str(mysql_total_hours)
)

mysql_total_vessels = int(
    mysql_total_vessels
)


print()
print(
    f"Date range      : "
    f"{min_date} → {max_date}"
)

print(
    f"Fishing hours   : "
    f"{mysql_total_hours:,.2f}"
)

print(
    f"Fishing vessels : "
    f"{mysql_total_vessels:,}"
)


# ============================================================
# SOURCE TOTALS
# ============================================================

raw_source_hours = (
    df["FishingHours"].sum()
)

mysql_compatible_source_hours = sum(
    (
        to_mysql_decimal(value)
        for value in df["FishingHours"]
    ),
    Decimal("0.00")
)

source_total_vessels = int(
    df["FishingVessels"].sum()
)


# ============================================================
# VALUE COMPARISON
# ============================================================

hours_difference = (
    mysql_total_hours
    - mysql_compatible_source_hours
)

hours_match = (
    hours_difference == Decimal("0.00")
)

vessels_match = (
    mysql_total_vessels
    == source_total_vessels
)


print()
print("=" * 70)
print("SOURCE vs MYSQL VALUE VALIDATION")
print("=" * 70)

print(
    f"Raw CSV fishing hours     : "
    f"{raw_source_hours:,.2f}"
)

print(
    f"Rounded CSV fishing hours : "
    f"{mysql_compatible_source_hours:,.2f}"
)

print(
    f"MySQL fishing hours       : "
    f"{mysql_total_hours:,.2f}"
)

print(
    f"Fishing hours difference  : "
    f"{hours_difference:,.2f}"
)

print(
    f"Fishing hours match       : "
    f"{hours_match}"
)

print(
    f"Fishing vessels match     : "
    f"{vessels_match}"
)


# ============================================================
# UNKNOWN SUMMARY
# ============================================================

cursor.execute("""
    SELECT COUNT(*)
    FROM fact_fishing_effort
    WHERE CountryKey = 0
""")

unknown_country_rows = (
    cursor.fetchone()[0]
)


cursor.execute("""
    SELECT COUNT(*)
    FROM fact_fishing_effort
    WHERE GearTypeKey = 0
""")

unknown_gear_rows = (
    cursor.fetchone()[0]
)


print()
print(
    f"Rows using UNKNOWN country: "
    f"{unknown_country_rows:,}"
)

print(
    f"Rows using UNKNOWN gear   : "
    f"{unknown_gear_rows:,}"
)


# ============================================================
# FINAL VALIDATION
# ============================================================

all_checks_pass = (
    mysql_rows == total_rows

    and duplicate_groups == 0

    and orphan_dates == 0

    and orphan_countries == 0

    and orphan_gears == 0

    and null_dates == 0

    and null_countries == 0

    and null_gears == 0

    and null_hours == 0

    and null_vessels == 0

    and hours_match

    and vessels_match

    and min_date == EXPECTED_MIN_DATE

    and max_date == EXPECTED_MAX_DATE
)


print()
print("=" * 70)


if all_checks_pass:

    print(
        "PASS — FACT FISHING EFFORT "
        "LOADED AND VALIDATED SUCCESSFULLY "
        "INTO MYSQL"
    )

else:

    print(
        "FAIL — ONE OR MORE VALIDATION "
        "CHECKS FAILED"
    )


print(
    f"Loading time: "
    f"{elapsed / 60:.2f} minutes"
)

print("=" * 70)


# ============================================================
# CLOSE
# ============================================================

cursor.close()
conn.close()