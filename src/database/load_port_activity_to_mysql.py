import os
import pandas as pd
import mysql.connector


# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..")
)

DIM_PORT_FILE = os.path.join(
    BASE_DIR,
    "data",
    "processed",
    "dimensions",
    "dim_port.csv"
)

FACT_PORT_FILE = os.path.join(
    BASE_DIR,
    "data",
    "processed",
    "gfw",
    "port_activity",
    "fact_port_activity.csv"
)

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": input("Enter MySQL password: "),
    "database": "maritime_intelligence"
}


# ============================================================
# CHECK FILES
# ============================================================

if not os.path.exists(DIM_PORT_FILE):
    raise FileNotFoundError(
        f"DimPort file not found:\n{DIM_PORT_FILE}"
    )

if not os.path.exists(FACT_PORT_FILE):
    raise FileNotFoundError(
        f"FactPortActivity file not found:\n{FACT_PORT_FILE}"
    )


# ============================================================
# CONNECT
# ============================================================

print("=" * 70)
print("LOADING PORT ACTIVITY INTO MYSQL")
print("=" * 70)

print("\nConnecting to MySQL...")

conn = mysql.connector.connect(**DB_CONFIG)

cursor = conn.cursor()

print("MySQL connection: SUCCESS")


# ============================================================
# VALIDATE DIM PORT
# ============================================================

print("\n" + "=" * 70)
print("VALIDATING DIM_PORT")
print("=" * 70)

dim_port = pd.read_csv(
    DIM_PORT_FILE,
    low_memory=False
)

csv_dim_count = len(dim_port)

cursor.execute(
    "SELECT COUNT(*) FROM dim_port"
)

mysql_dim_count = cursor.fetchone()[0]

print(
    f"CSV rows   : {csv_dim_count:,}"
)

print(
    f"MySQL rows : {mysql_dim_count:,}"
)


if mysql_dim_count == 0:

    print("\nDimPort is empty. Loading records...")

    dim_port = dim_port.where(
        pd.notna(dim_port),
        None
    )

    dim_port_sql = """
    INSERT INTO dim_port (
        PortKey,
        PortID,
        PortName,
        PortFlag,
        PortLatitude,
        PortLongitude
    )
    VALUES (%s, %s, %s, %s, %s, %s)
    """

    values = [
        (
            int(row.PortKey),
            row.PortID,
            row.PortName,
            row.PortFlag,
            row.PortLatitude,
            row.PortLongitude
        )
        for row in dim_port.itertuples(index=False)
    ]

    cursor.executemany(
        dim_port_sql,
        values
    )

    conn.commit()

    print("DimPort loaded successfully.")

elif mysql_dim_count == csv_dim_count:

    print(
        "DimPort already contains the expected "
        "number of rows."
    )

    print("No DimPort insert required.")

else:

    raise ValueError(
        "DimPort row-count mismatch between CSV "
        "and MySQL."
    )


# ============================================================
# VALIDATE DIM PORT KEYS
# ============================================================

cursor.execute("""
    SELECT
        MIN(PortKey),
        MAX(PortKey),
        COUNT(DISTINCT PortKey)
    FROM dim_port
""")

min_port_key, max_port_key, unique_port_keys = (
    cursor.fetchone()
)

print("\nDimPort validation:")

print(
    f"Minimum PortKey      : {min_port_key}"
)

print(
    f"Maximum PortKey      : {max_port_key}"
)

print(
    f"Unique PortKeys      : {unique_port_keys:,}"
)

if unique_port_keys != csv_dim_count:

    raise ValueError(
        "DimPort contains duplicate PortKeys."
    )

print("DimPort: PASS")


# ============================================================
# CHECK WHETHER FACT ALREADY EXISTS
# ============================================================

print("\n" + "=" * 70)
print("CHECKING FACT_PORT_ACTIVITY")
print("=" * 70)

cursor.execute(
    "SELECT COUNT(*) FROM fact_port_activity"
)

existing_fact_count = cursor.fetchone()[0]

print(
    f"Existing MySQL fact rows: "
    f"{existing_fact_count:,}"
)

if existing_fact_count > 0:

    raise ValueError(
        "FactPortActivity already contains data. "
        "Loader stopped to prevent duplicate inserts."
    )


# ============================================================
# LOAD FACT PORT ACTIVITY
# ============================================================

print("\n" + "=" * 70)
print("LOADING FACT_PORT_ACTIVITY")
print("=" * 70)

fact_port = pd.read_csv(
    FACT_PORT_FILE,
    low_memory=False
)

print(
    f"CSV rows: {len(fact_port):,}"
)


# ============================================================
# TIMESTAMP CONVERSION
# ============================================================

for column in [
    "StartTimestamp",
    "EndTimestamp"
]:

    fact_port[column] = pd.to_datetime(
        fact_port[column],
        errors="coerce"
    )


# ============================================================
# NULL CONVERSION
# ============================================================

fact_port = fact_port.where(
    pd.notna(fact_port),
    None
)


# ============================================================
# SQL
# ============================================================

fact_port_sql = """
INSERT INTO fact_port_activity (
    PortActivityKey,
    EventID,
    VisitID,
    DateKey,
    VesselKey,
    CountryKey,
    VesselTypeKey,
    StartPortKey,
    EndPortKey,
    StartTimestamp,
    EndTimestamp,
    DurationHours,
    Latitude,
    Longitude,
    Confidence,
    StartAtDock,
    EndAtDock,
    StartDistanceFromShoreKm,
    EndDistanceFromShoreKm,
    StartDistanceFromPortKm,
    EndDistanceFromPortKm
)
VALUES (
    %s, %s, %s, %s, %s, %s, %s,
    %s, %s, %s, %s, %s, %s, %s,
    %s, %s, %s, %s, %s, %s, %s
)
"""


# ============================================================
# LOAD IN BATCHES
# ============================================================

BATCH_SIZE = 500

total_loaded = 0

try:

    for start in range(
        0,
        len(fact_port),
        BATCH_SIZE
    ):

        batch = fact_port.iloc[
            start:start + BATCH_SIZE
        ]

        values = [
            row
            for row in batch.itertuples(
                index=False,
                name=None
            )
        ]

        cursor.executemany(
            fact_port_sql,
            values
        )

        conn.commit()

        total_loaded += len(values)

        print(
            f"Loaded: {total_loaded:,} / "
            f"{len(fact_port):,}"
        )


except Exception:

    conn.rollback()

    raise


# ============================================================
# VERIFY FACT COUNT
# ============================================================

cursor.execute(
    "SELECT COUNT(*) FROM fact_port_activity"
)

mysql_fact_count = cursor.fetchone()[0]

print("\n" + "=" * 70)
print("MYSQL VALIDATION")
print("=" * 70)

print(
    f"Fact CSV rows : {len(fact_port):,}"
)

print(
    f"MySQL rows    : {mysql_fact_count:,}"
)


if mysql_fact_count != len(fact_port):

    raise ValueError(
        "FactPortActivity row-count mismatch."
    )

print("FactPortActivity row count: PASS")


# ============================================================
# DUPLICATE CHECK
# ============================================================

cursor.execute("""
    SELECT
        COUNT(*) AS total_rows,
        COUNT(DISTINCT EventID) AS unique_events,
        COUNT(DISTINCT VisitID) AS unique_visits
    FROM fact_port_activity
""")

total_rows, unique_events, unique_visits = (
    cursor.fetchone()
)

print("\nDuplicate validation:")

print(
    f"Total rows       : {total_rows:,}"
)

print(
    f"Unique Event IDs : {unique_events:,}"
)

print(
    f"Unique Visit IDs : {unique_visits:,}"
)


if total_rows != unique_events:

    raise ValueError(
        "Duplicate EventID detected."
    )

if total_rows != unique_visits:

    raise ValueError(
        "Duplicate VisitID detected."
    )

print("EventID uniqueness: PASS")
print("VisitID uniqueness: PASS")


# ============================================================
# FOREIGN KEY VALIDATION
# ============================================================

print("\nForeign-key validation:")

checks = {

    "Date": """
        SELECT COUNT(*)
        FROM fact_port_activity f
        LEFT JOIN dim_date d
            ON f.DateKey = d.DateKey
        WHERE d.DateKey IS NULL
    """,

    "Vessel": """
        SELECT COUNT(*)
        FROM fact_port_activity f
        LEFT JOIN dim_vessel d
            ON f.VesselKey = d.VesselKey
        WHERE d.VesselKey IS NULL
    """,

    "Country": """
        SELECT COUNT(*)
        FROM fact_port_activity f
        LEFT JOIN dim_country d
            ON f.CountryKey = d.CountryKey
        WHERE d.CountryKey IS NULL
    """,

    "VesselType": """
        SELECT COUNT(*)
        FROM fact_port_activity f
        LEFT JOIN dim_vessel_type d
            ON f.VesselTypeKey = d.VesselTypeKey
        WHERE d.VesselTypeKey IS NULL
    """,

    "StartPort": """
        SELECT COUNT(*)
        FROM fact_port_activity f
        LEFT JOIN dim_port d
            ON f.StartPortKey = d.PortKey
        WHERE d.PortKey IS NULL
    """,

    "EndPort": """
        SELECT COUNT(*)
        FROM fact_port_activity f
        LEFT JOIN dim_port d
            ON f.EndPortKey = d.PortKey
        WHERE d.PortKey IS NULL
    """
}


for name, query in checks.items():

    cursor.execute(query)

    count = cursor.fetchone()[0]

    print(
        f"Missing {name:<12}: {count}"
    )

    if count != 0:

        raise ValueError(
            f"Foreign-key validation failed: {name}"
        )


print("\nAll foreign-key checks: PASS")


# ============================================================
# FINAL SUMMARY
# ============================================================

print("\n" + "=" * 70)
print("PORT ACTIVITY MYSQL LOAD COMPLETE")
print("=" * 70)

print(
    f"DimPort rows          : {mysql_dim_count:,}"
)

print(
    f"FactPortActivity rows : {mysql_fact_count:,}"
)

print(
    "Status                : PASS"
)


# ============================================================
# CLOSE
# ============================================================

cursor.close()
conn.close()

print("\nMySQL connection closed.")