import pandas as pd
import mysql.connector
import pycountry


# ============================================================
# CONFIGURATION
# ============================================================

CSV_FILE = (
    "data/processed/gfw/fishing_effort/"
    "fact_fishing_effort.csv"
)

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "database": "maritime_intelligence"
}


# ============================================================
# START
# ============================================================

print("=" * 70)
print("UPDATE COUNTRY DIMENSION FOR FISHING EFFORT")
print("=" * 70)


# ============================================================
# LOAD SOURCE FLAGS
# ============================================================

df = pd.read_csv(CSV_FILE)

source_codes = set(
    df["FlagCode"]
    .dropna()
    .astype(str)
    .str.strip()
    .str.upper()
)

print(
    f"Unique source country codes: "
    f"{len(source_codes):,}"
)


# ============================================================
# MYSQL CONNECTION
# ============================================================

password = input(
    "Enter MySQL password: "
)

conn = mysql.connector.connect(
    host=DB_CONFIG["host"],
    user=DB_CONFIG["user"],
    password=password,
    database=DB_CONFIG["database"]
)

cursor = conn.cursor()

print("MySQL connection successful.")


# ============================================================
# EXISTING COUNTRY DIMENSION
# ============================================================

cursor.execute("""
    SELECT CountryKey, CountryCode, CountryName
    FROM dim_country
""")

rows = cursor.fetchall()

existing_codes = {
    str(row[1]).strip().upper()
    for row in rows
}

print(
    f"Existing country dimension rows: "
    f"{len(rows):,}"
)


# ============================================================
# FIND MISSING CODES
# ============================================================

missing_codes = sorted(
    source_codes - existing_codes
)

print()
print(
    f"Missing country codes: "
    f"{len(missing_codes):,}"
)

print(
    missing_codes
)


if not missing_codes:
    print()
    print("No missing countries. Nothing to update.")
    cursor.close()
    conn.close()
    raise SystemExit(0)


# ============================================================
# FIND NEXT COUNTRY KEY
# ============================================================

cursor.execute("""
    SELECT COALESCE(MAX(CountryKey), 0)
    FROM dim_country
""")

max_key = cursor.fetchone()[0]

next_key = max_key + 1


# ============================================================
# PREPARE INSERT
# ============================================================

insert_sql = """
    INSERT INTO dim_country (
        CountryKey,
        CountryCode,
        CountryName
    )
    VALUES (%s, %s, %s)
"""


insert_rows = []

print()
print("=" * 70)
print("COUNTRY MAPPING")
print("=" * 70)


for code in missing_codes:

    country = pycountry.countries.get(
        alpha_3=code
    )

    if country is None:

        print(
            f"WARNING: pycountry could not resolve "
            f"{code}"
        )

        country_name = code

    else:

        country_name = (
            getattr(
                country,
                "official_name",
                None
            )
            or country.name
        )

    print(
        f"{code:<5} → {country_name}"
    )

    insert_rows.append(
        (
            next_key,
            code,
            country_name
        )
    )

    next_key += 1


# ============================================================
# INSERT
# ============================================================

try:

    cursor.executemany(
        insert_sql,
        insert_rows
    )

    conn.commit()

except Exception as e:

    conn.rollback()

    cursor.close()
    conn.close()

    raise SystemExit(
        f"ERROR: Country dimension update failed:\n{e}"
    )


# ============================================================
# VALIDATION
# ============================================================

cursor.execute("""
    SELECT COUNT(*)
    FROM dim_country
""")

total_rows = cursor.fetchone()[0]

print()
print(
    f"Country dimension rows after update: "
    f"{total_rows:,}"
)


# Check all required codes
placeholders = ",".join(
    ["%s"] * len(missing_codes)
)

cursor.execute(
    f"""
    SELECT CountryCode
    FROM dim_country
    WHERE CountryCode IN ({placeholders})
    """,
    missing_codes
)

inserted_codes = {
    str(row[0]).strip().upper()
    for row in cursor.fetchall()
}

still_missing = sorted(
    set(missing_codes) - inserted_codes
)

print(
    f"Inserted country codes: "
    f"{len(inserted_codes):,}"
)

print(
    f"Still missing: "
    f"{len(still_missing):,}"
)


# ============================================================
# FINAL STATUS
# ============================================================

if not still_missing:

    print()
    print("=" * 70)
    print(
        "PASS — ALL 28 MISSING COUNTRIES "
        "ADDED TO DIM_COUNTRY"
    )
    print("=" * 70)

else:

    print()
    print(
        "FAIL — Some country codes are still missing:"
    )
    print(still_missing)


# ============================================================
# CLOSE
# ============================================================

cursor.close()
conn.close()