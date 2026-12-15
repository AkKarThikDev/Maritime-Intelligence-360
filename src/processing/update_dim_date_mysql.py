import os
import pandas as pd
import mysql.connector


# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..")
)

DIM_DATE_FILE = os.path.join(
    BASE_DIR,
    "data",
    "processed",
    "dimensions",
    "dim_date.csv"
)


# ============================================================
# MYSQL CONFIGURATION
# ============================================================

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": input("Enter MySQL password: "),
    "database": "maritime_intelligence"
}


# ============================================================
# CHECK FILE
# ============================================================

if not os.path.exists(DIM_DATE_FILE):

    raise FileNotFoundError(
        f"DimDate file not found:\n{DIM_DATE_FILE}"
    )


# ============================================================
# START
# ============================================================

print("=" * 70)
print("UPDATING MYSQL DIM_DATE")
print("=" * 70)

print("\nCSV:")
print(DIM_DATE_FILE)


# ============================================================
# LOAD CSV
# ============================================================

dim_date = pd.read_csv(
    DIM_DATE_FILE,
    low_memory=False
)

print(
    f"\nCSV rows        : {len(dim_date):,}"
)

print(
    f"CSV minimum date: {dim_date['Date'].min()}"
)

print(
    f"CSV maximum date: {dim_date['Date'].max()}"
)


# ============================================================
# CONNECT
# ============================================================

print("\nConnecting to MySQL...")

conn = mysql.connector.connect(
    **DB_CONFIG
)

cursor = conn.cursor()

print("MySQL connection: SUCCESS")


# ============================================================
# CHECK CURRENT MYSQL DIM DATE
# ============================================================

cursor.execute("""
    SELECT
        COUNT(*),
        MIN(Date),
        MAX(Date)
    FROM dim_date
""")

current_count, current_min, current_max = cursor.fetchone()

print("\nCurrent MySQL DimDate:")
print(f"Rows     : {current_count:,}")
print(f"Min Date : {current_min}")
print(f"Max Date : {current_max}")


# ============================================================
# INSERT MISSING DATES ONLY
# ============================================================

insert_sql = """
INSERT IGNORE INTO dim_date (
    DateKey,
    Date,
    Year,
    Quarter,
    MonthNumber,
    MonthName,
    MonthShort,
    WeekNumber,
    Day,
    DayName,
    DayOfWeek,
    IsWeekend
)
VALUES (
    %s, %s, %s, %s, %s, %s,
    %s, %s, %s, %s, %s, %s
)
"""


values = []

for row in dim_date.itertuples(
    index=False
):

    values.append(
        (
            int(row.DateKey),
            pd.to_datetime(row.Date).date(),
            int(row.Year),
            row.Quarter,
            int(row.MonthNumber),
            row.MonthName,
            row.MonthShort,
            int(row.WeekNumber),
            int(row.Day),
            row.DayName,
            int(row.DayOfWeek),
            bool(row.IsWeekend)
        )
    )


print(
    f"\nPreparing {len(values):,} date records..."
)


cursor.executemany(
    insert_sql,
    values
)

conn.commit()


# ============================================================
# VERIFY
# ============================================================

cursor.execute("""
    SELECT
        COUNT(*),
        MIN(Date),
        MAX(Date)
    FROM dim_date
""")

new_count, new_min, new_max = cursor.fetchone()


print("\n" + "=" * 70)
print("MYSQL DIM_DATE VALIDATION")
print("=" * 70)

print(
    f"CSV rows        : {len(dim_date):,}"
)

print(
    f"MySQL rows      : {new_count:,}"
)

print(
    f"MySQL minimum    : {new_min}"
)

print(
    f"MySQL maximum    : {new_max}"
)


# ============================================================
# VALIDATION
# ============================================================

if new_count != len(dim_date):

    raise ValueError(
        "DimDate row-count mismatch."
    )


if str(new_min) != "2019-01-01":

    raise ValueError(
        f"Unexpected minimum date: {new_min}"
    )


if str(new_max) != "2025-12-31":

    raise ValueError(
        f"Unexpected maximum date: {new_max}"
    )


print("\nDimDate row count : PASS")
print("DimDate date range: PASS")
print("STATUS             : PASS")


# ============================================================
# CLOSE
# ============================================================

cursor.close()
conn.close()

print("\nMySQL connection closed.")