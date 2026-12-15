
from src.ml.database_connection import get_mysql_connection

connection = get_mysql_connection()
cursor = connection.cursor()

tables = [
    "fact_vessel_activity",
    "fact_weather_ocean",
    "dim_date",
    "dim_vessel",
    "dim_location"
]

for table in tables:

    print("\n" + "=" * 70)
    print(f"TABLE: {table}")
    print("=" * 70)

    cursor.execute(f"DESCRIBE `{table}`")

    columns = cursor.fetchall()

    for column in columns:
        print(
            f"Column: {column[0]:30} "
            f"Type: {column[1]:20} "
            f"Null: {column[2]}"
        )

    cursor.execute(f"SELECT COUNT(*) FROM `{table}`")
    count = cursor.fetchone()[0]

    print(f"\nTotal rows: {count:,}")

cursor.close()
connection.close()

print("\nDatabase inspection completed.")
