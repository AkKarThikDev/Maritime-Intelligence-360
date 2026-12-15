import pandas as pd
import mysql.connector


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
print("UPDATE GEAR TYPE DIMENSION FOR FISHING EFFORT")
print("=" * 70)


# ============================================================
# LOAD SOURCE
# ============================================================

df = pd.read_csv(CSV_FILE)

source_gears = set(
    df["GearType"]
    .dropna()
    .astype(str)
    .str.strip()
    .str.upper()
)

print(
    f"Unique source gear types: "
    f"{len(source_gears):,}"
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
# EXISTING GEAR DIMENSION
# ============================================================

cursor.execute("""
    SELECT GearTypeKey, GearType
    FROM dim_gear_type
""")

rows = cursor.fetchall()

existing_gears = {
    str(row[1]).strip().upper()
    for row in rows
}

print(
    f"Existing gear dimension rows: "
    f"{len(rows):,}"
)


# ============================================================
# FIND MISSING GEAR TYPES
# ============================================================

missing_gears = sorted(
    source_gears - existing_gears
)

print()
print(
    f"Missing gear types: "
    f"{len(missing_gears):,}"
)

print(
    missing_gears
)


if not missing_gears:

    print()
    print("No missing gear types. Nothing to update.")

    cursor.close()
    conn.close()

    raise SystemExit(0)


# ============================================================
# FIND NEXT KEY
# ============================================================

cursor.execute("""
    SELECT COALESCE(MAX(GearTypeKey), 0)
    FROM dim_gear_type
""")

max_key = cursor.fetchone()[0]

next_key = max_key + 1


# ============================================================
# INSERT
# ============================================================

insert_sql = """
    INSERT INTO dim_gear_type (
        GearTypeKey,
        GearType
    )
    VALUES (%s, %s)
"""

insert_rows = []

print()
print("=" * 70)
print("GEAR TYPE MAPPING")
print("=" * 70)

for gear in missing_gears:

    print(
        f"{next_key:>3} → {gear}"
    )

    insert_rows.append(
        (
            next_key,
            gear
        )
    )

    next_key += 1


# ============================================================
# DATABASE UPDATE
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
        f"ERROR: Gear dimension update failed:\n{e}"
    )


# ============================================================
# VALIDATION
# ============================================================

cursor.execute("""
    SELECT COUNT(*)
    FROM dim_gear_type
""")

total_rows = cursor.fetchone()[0]

print()
print(
    f"Gear dimension rows after update: "
    f"{total_rows:,}"
)


# Check inserted values
placeholders = ",".join(
    ["%s"] * len(missing_gears)
)

cursor.execute(
    f"""
    SELECT GearType
    FROM dim_gear_type
    WHERE GearType IN ({placeholders})
    """,
    missing_gears
)

inserted_gears = {
    str(row[0]).strip().upper()
    for row in cursor.fetchall()
}

still_missing = sorted(
    set(missing_gears) - inserted_gears
)

print(
    f"Inserted gear types: "
    f"{len(inserted_gears):,}"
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
        "PASS — ALL MISSING GEAR TYPES "
        "ADDED TO DIM_GEAR_TYPE"
    )
    print("=" * 70)

else:

    print()
    print(
        "FAIL — Some gear types are still missing:"
    )
    print(still_missing)


# ============================================================
# CLOSE
# ============================================================

cursor.close()
conn.close()