import os
import pandas as pd
import mysql.connector
from mysql.connector import Error

# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..")
)

DIMENSION_DIR = os.path.join(
    BASE_DIR,
    "data",
    "processed",
    "dimensions"
)

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": input("Enter MySQL password: "),
    "database": "maritime_intelligence",
    "allow_local_infile": True
}


# ============================================================
# DIMENSION CONFIGURATION
# ============================================================

DIMENSIONS = {
    "dim_date": {
        "file": "dim_date.csv",
        "columns": [
            "DateKey",
            "Date",
            "Year",
            "Quarter",
            "MonthNumber",
            "MonthName",
            "MonthShort",
            "WeekNumber",
            "Day",
            "DayName",
            "DayOfWeek",
            "IsWeekend"
        ],
        "insert_sql": """
            INSERT INTO dim_date (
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
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
    },

    "dim_vessel_type": {
        "file": "dim_vessel_type.csv",
        "columns": [
            "VesselTypeKey",
            "VesselType"
        ],
        "insert_sql": """
            INSERT INTO dim_vessel_type (
                VesselTypeKey,
                VesselType
            )
            VALUES (%s, %s)
        """
    },

    "dim_gear_type": {
        "file": "dim_gear_type.csv",
        "columns": [
            "GearTypeKey",
            "GearType"
        ],
        "insert_sql": """
            INSERT INTO dim_gear_type (
                GearTypeKey,
                GearType
            )
            VALUES (%s, %s)
        """
    },

    "dim_country": {
        "file": "dim_country.csv",
        "columns": [
            "CountryKey",
            "CountryCode"
        ],
        "insert_sql": """
            INSERT INTO dim_country (
                CountryKey,
                CountryCode
            )
            VALUES (%s, %s)
        """
    },

    "dim_location": {
        "file": "dim_location.csv",
        "columns": [
            "LocationKey",
            "Latitude",
            "Longitude"
        ],
        "insert_sql": """
            INSERT INTO dim_location (
                LocationKey,
                Latitude,
                Longitude
            )
            VALUES (%s, %s, %s)
        """
    },

    "dim_vessel": {
        "file": "dim_vessel.csv",
        "columns": [
            "VesselKey",
            "vesselId",
            "mmsi",
            "imo",
            "shipName",
            "callsign",
            "flag",
            "vesselType",
            "geartype"
        ],
        "insert_sql": """
            INSERT INTO dim_vessel (
                VesselKey,
                vesselId,
                mmsi,
                imo,
                shipName,
                callsign,
                flag,
                vesselType,
                geartype
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
    }
}


# ============================================================
# HELPERS
# ============================================================

def clean_value(value):
    """
    Convert pandas NaN/NaT values to Python None
    so MySQL stores them as NULL.
    """
    if pd.isna(value):
        return None

    return value


def load_dimension(cursor, table_name, config):
    """
    Load one dimension CSV into MySQL.
    """

    file_path = os.path.join(
        DIMENSION_DIR,
        config["file"]
    )

    print("\n" + "=" * 70)
    print(f"Loading: {table_name}")
    print("=" * 70)

    if not os.path.exists(file_path):
        raise FileNotFoundError(
            f"Dimension file not found:\n{file_path}"
        )

    print(f"File: {file_path}")

    # --------------------------------------------------------
    # Read CSV
    # --------------------------------------------------------

    df = pd.read_csv(
        file_path,
        low_memory=False
    )

    print(f"CSV rows: {len(df):,}")

    # --------------------------------------------------------
    # Check columns
    # --------------------------------------------------------

    missing_columns = [
        col for col in config["columns"]
        if col not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing columns in {table_name}: "
            f"{missing_columns}"
        )

    df = df[config["columns"]]

    # --------------------------------------------------------
    # Convert pandas values
    # --------------------------------------------------------

    rows = []

    for row in df.itertuples(index=False, name=None):
        cleaned_row = tuple(
            clean_value(value)
            for value in row
        )
        rows.append(cleaned_row)

    # --------------------------------------------------------
    # Insert
    # --------------------------------------------------------

    cursor.executemany(
        config["insert_sql"],
        rows
    )

    print(
        f"Inserted: {cursor.rowcount:,} rows"
    )


# ============================================================
# MAIN
# ============================================================

def main():

    connection = None

    try:

        print("\n")
        print("=" * 70)
        print("MARITIME INTELLIGENCE")
        print("MYSQL DIMENSION LOADER")
        print("=" * 70)

        # ----------------------------------------------------
        # Connect
        # ----------------------------------------------------

        print("\nConnecting to MySQL...")

        connection = mysql.connector.connect(
            **DB_CONFIG
        )

        if not connection.is_connected():
            raise ConnectionError(
                "Could not connect to MySQL."
            )

        print("MySQL connection: SUCCESS")

        cursor = connection.cursor()

        # ----------------------------------------------------
        # Load dimensions
        # ----------------------------------------------------

        # Load order is intentionally chosen so that
        # independent dimension tables are inserted first.

        load_order = [
            "dim_date",
            "dim_vessel_type",
            "dim_gear_type",
            "dim_country",
            "dim_location",
            "dim_vessel"
        ]

        for table_name in load_order:

            load_dimension(
                cursor,
                table_name,
                DIMENSIONS[table_name]
            )

            # Commit after each dimension
            # so one failure doesn't roll back everything.
            connection.commit()

            print(
                f"{table_name}: COMMITTED"
            )

        # ----------------------------------------------------
        # Close
        # ----------------------------------------------------

        cursor.close()

        print("\n" + "=" * 70)
        print("ALL DIMENSIONS LOADED SUCCESSFULLY")
        print("=" * 70)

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

        if connection and connection.is_connected():
            connection.close()
            print("\nMySQL connection closed.")


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    main()      