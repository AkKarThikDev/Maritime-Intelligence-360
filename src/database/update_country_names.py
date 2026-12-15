import pandas as pd
import mysql.connector
from pathlib import Path
import getpass


# ============================================================
# CONFIGURATION
# ============================================================

CSV_FILE = Path(
    "data/processed/dimensions/dim_country.csv"
)

DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "database": "maritime_intelligence"
}


# ============================================================
# MAIN
# ============================================================

def main():

    print("=" * 70)
    print("MARITIME INTELLIGENCE")
    print("COUNTRY NAME MYSQL UPDATE")
    print("=" * 70)

    password = getpass.getpass("Enter MySQL password: ")

    print("\nReading country dimension...")

    df = pd.read_csv(CSV_FILE)

    print(f"CSV rows: {len(df):,}")

    connection = None
    cursor = None

    try:

        print("\nConnecting to MySQL...")

        connection = mysql.connector.connect(
            host=DB_CONFIG["host"],
            port=DB_CONFIG["port"],
            user=DB_CONFIG["user"],
            password=password,
            database=DB_CONFIG["database"]
        )

        cursor = connection.cursor()

        print("MySQL connection: SUCCESS")

        # ----------------------------------------------------
        # Update CountryName using CountryKey
        # ----------------------------------------------------

        sql = """
        UPDATE dim_country
        SET CountryName = %s
        WHERE CountryKey = %s
        """

        rows = [
            (
                str(row.CountryName),
                int(row.CountryKey)
            )
            for row in df.itertuples(index=False)
        ]

        cursor.executemany(sql, rows)

        connection.commit()

        print(f"\nRows updated: {cursor.rowcount:,}")

        # ----------------------------------------------------
        # Verification
        # ----------------------------------------------------

        cursor.execute(
            "SELECT COUNT(*) FROM dim_country"
        )

        total_rows = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM dim_country
            WHERE CountryName IS NULL
            """
        )

        null_names = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT CountryKey, CountryCode, CountryName
            FROM dim_country
            ORDER BY CountryKey
            LIMIT 15
            """
        )

        preview = cursor.fetchall()

        print("\nMySQL row count:")
        print(f"dim_country: {total_rows:,}")

        print("\nNULL CountryName values:")
        print(null_names)

        print("\nPreview:")

        for row in preview:
            print(row)

        # ----------------------------------------------------
        # Final status
        # ----------------------------------------------------

        if total_rows == 201 and null_names == 0:
            print("\n" + "=" * 70)
            print("COUNTRY NAME UPDATE: PASS")
            print("=" * 70)
        else:
            print("\n" + "=" * 70)
            print("COUNTRY NAME UPDATE: REVIEW REQUIRED")
            print("=" * 70)

    except Exception as e:

        if connection:
            connection.rollback()

        print("\nERROR:")
        print(e)

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()

        print("\nMySQL connection closed.")


if __name__ == "__main__":
    main()