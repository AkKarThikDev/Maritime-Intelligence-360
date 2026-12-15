import os
import time
import pandas as pd
import mysql.connector
from mysql.connector import Error

# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..")
)

FACT_FILE = os.path.join(
    BASE_DIR,
    "data",
    "processed",
    "gfw",
    "fact_vessel_activity",
    "fact_vessel_activity_final.csv"
)

CHUNK_SIZE = 50_000

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": input("Enter MySQL password: "),
    "database": "maritime_intelligence",
    "autocommit": False
}


# ============================================================
# MYSQL INSERT
# ============================================================

INSERT_SQL = """
INSERT INTO fact_vessel_activity (
    ActivityKey,
    DateKey,
    VesselKey,
    CountryKey,
    VesselTypeKey,
    GearTypeKey,
    LocationKey,
    hours,
    lat,
    lon,
    entryTimestamp,
    exitTimestamp,
    firstTransmissionDate,
    lastTransmissionDate
)
VALUES (
    %s, %s, %s, %s, %s, %s, %s,
    %s, %s, %s,
    %s, %s, %s, %s
)
"""


# ============================================================
# HELPERS
# ============================================================

def clean_value(value):
    """
    Convert pandas NaN/NaT to Python None
    so MySQL stores them as NULL.
    """

    if pd.isna(value):
        return None

    return value


def prepare_chunk(df):
    """
    Prepare one CSV chunk for MySQL.

    IMPORTANT:
    ActivityKey already exists in the final CSV.
    We therefore preserve it and do NOT generate
    another ActivityKey.
    """

    required_columns = [
        "ActivityKey",
        "DateKey",
        "VesselKey",
        "CountryKey",
        "VesselTypeKey",
        "GearTypeKey",
        "LocationKey",
        "hours",
        "lat",
        "lon",
        "entryTimestamp",
        "exitTimestamp",
        "firstTransmissionDate",
        "lastTransmissionDate"
    ]

    # --------------------------------------------------------
    # Verify columns
    # --------------------------------------------------------

    missing_columns = [
        column
        for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing columns in fact CSV: {missing_columns}"
        )

    # --------------------------------------------------------
    # Select only required columns
    # --------------------------------------------------------

    df = df[required_columns].copy()

    # --------------------------------------------------------
    # Convert timestamp columns
    # --------------------------------------------------------

    date_columns = [
        "entryTimestamp",
        "exitTimestamp",
        "firstTransmissionDate",
        "lastTransmissionDate"
    ]

    for column in date_columns:

        df[column] = pd.to_datetime(
            df[column],
            errors="coerce"
        )

    # --------------------------------------------------------
    # Convert rows to Python tuples
    # --------------------------------------------------------

    rows = []

    for row in df.itertuples(
        index=False,
        name=None
    ):

        rows.append(
            tuple(
                clean_value(value)
                for value in row
            )
        )

    return rows


# ============================================================
# MAIN
# ============================================================

def main():

    connection = None
    cursor = None

    start_time = time.time()

    total_inserted = 0
    chunk_number = 0

    print("\n")
    print("=" * 75)
    print("MARITIME INTELLIGENCE")
    print("FACT VESSEL ACTIVITY MYSQL LOADER")
    print("=" * 75)

    print("\nInput file:")
    print(FACT_FILE)

    # --------------------------------------------------------
    # Check file
    # --------------------------------------------------------

    if not os.path.exists(FACT_FILE):

        raise FileNotFoundError(
            f"\nFact CSV not found:\n{FACT_FILE}"
        )

    file_size_gb = (
        os.path.getsize(FACT_FILE)
        / (1024 ** 3)
    )

    print(
        f"\nInput file size: "
        f"{file_size_gb:.2f} GB"
    )

    print(
        f"Chunk size: "
        f"{CHUNK_SIZE:,} rows"
    )

    try:

        # ----------------------------------------------------
        # Connect
        # ----------------------------------------------------

        print("\nConnecting to MySQL...")

        connection = mysql.connector.connect(
            **DB_CONFIG
        )

        if not connection.is_connected():

            raise ConnectionError(
                "MySQL connection failed."
            )

        cursor = connection.cursor()

        print("MySQL connection: SUCCESS")

        # ----------------------------------------------------
        # Check existing rows
        # ----------------------------------------------------

        cursor.execute(
            "SELECT COUNT(*) FROM fact_vessel_activity"
        )

        existing_rows = cursor.fetchone()[0]

        print(
            f"\nExisting fact rows: "
            f"{existing_rows:,}"
        )

        # ----------------------------------------------------
        # Safety check
        # ----------------------------------------------------

        if existing_rows > 0:

            print(
                "\nWARNING: fact_vessel_activity "
                "already contains data."
            )

            response = input(
                "Delete existing fact rows and reload? "
                "(YES/NO): "
            )

            if response.strip().upper() != "YES":

                print(
                    "\nLoad cancelled safely."
                )

                return

            print(
                "\nDeleting existing fact rows..."
            )

            cursor.execute(
                "DELETE FROM fact_vessel_activity"
            )

            connection.commit()

            print(
                "Existing fact rows deleted."
            )

        # ----------------------------------------------------
        # Read CSV in chunks
        # ----------------------------------------------------

        print("\nStarting fact table loading...")
        print("-" * 75)

        csv_reader = pd.read_csv(
            FACT_FILE,
            chunksize=CHUNK_SIZE,
            low_memory=False
        )

        # ----------------------------------------------------
        # Process chunks
        # ----------------------------------------------------

        for df in csv_reader:

            chunk_number += 1

            chunk_start = time.time()

            rows = prepare_chunk(df)

            cursor.executemany(
                INSERT_SQL,
                rows
            )

            connection.commit()

            inserted = len(rows)

            total_inserted += inserted

            chunk_time = (
                time.time() - chunk_start
            )

            elapsed = (
                time.time() - start_time
            )

            print(
                f"Chunk {chunk_number:>4} | "
                f"Rows: {inserted:>6,} | "
                f"Total: {total_inserted:>10,} | "
                f"Chunk time: {chunk_time:>6.1f}s | "
                f"Elapsed: {elapsed / 60:>7.1f} min"
            )

        # ----------------------------------------------------
        # MySQL row count
        # ----------------------------------------------------

        cursor.execute(
            "SELECT COUNT(*) "
            "FROM fact_vessel_activity"
        )

        mysql_count = cursor.fetchone()[0]

        total_time = (
            time.time() - start_time
        )

        # ----------------------------------------------------
        # Final result
        # ----------------------------------------------------

        print("\n")
        print("=" * 75)
        print("FACT LOAD COMPLETE")
        print("=" * 75)

        print(
            f"\nCSV rows loaded : "
            f"{total_inserted:,}"
        )

        print(
            f"MySQL rows      : "
            f"{mysql_count:,}"
        )

        print(
            f"Total time      : "
            f"{total_time / 60:.2f} minutes"
        )

        if mysql_count == total_inserted:

            print(
                "\nSTATUS: PASS ✅"
            )

        else:

            print(
                "\nSTATUS: FAILED ❌"
            )

            print(
                "CSV and MySQL row counts do not match."
            )

    except Error as e:

        print("\nMYSQL ERROR:")
        print(e)

        if connection:
            connection.rollback()

    except Exception as e:

        print("\nERROR:")
        print(e)

        if connection:
            connection.rollback()

    finally:

        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()

        print("\nMySQL connection closed.")


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    main()