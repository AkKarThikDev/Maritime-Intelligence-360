
import os
import pandas as pd

from src.ml.database_connection import get_mysql_connection


# --------------------------------------------------
# DATABASE CONNECTION
# --------------------------------------------------

connection = get_mysql_connection()

print("\nBuilding monthly vessel activity dataset...")


# --------------------------------------------------
# MONTHLY AGGREGATION QUERY
# --------------------------------------------------

query = """
SELECT
    d.Year,
    d.MonthNumber,
    MIN(d.Date) AS Month_Start,
    MAX(d.Date) AS Month_End,

    COUNT(*) AS Total_Activity_Records,

    COUNT(DISTINCT f.VesselKey)
        AS Unique_Vessels,

    ROUND(SUM(f.hours), 2)
        AS Total_Activity_Hours,

    ROUND(AVG(f.hours), 2)
        AS Average_Activity_Hours

FROM fact_vessel_activity f

INNER JOIN dim_date d
    ON f.DateKey = d.DateKey

GROUP BY
    d.Year,
    d.MonthNumber

ORDER BY
    d.Year,
    d.MonthNumber
"""


# --------------------------------------------------
# EXECUTE QUERY
# --------------------------------------------------

df = pd.read_sql(query, connection)

connection.close()


# --------------------------------------------------
# DISPLAY RESULTS
# --------------------------------------------------

print("\nMONTHLY ACTIVITY DATASET")
print("=" * 80)

print(df.to_string(index=False))

print("\nDATASET SUMMARY")
print("=" * 80)

print("Total months:", len(df))
print("Total activity records:", f"{df['Total_Activity_Records'].sum():,}")
print(
    "Total activity hours:",
    f"{df['Total_Activity_Hours'].sum():,.2f}"
)

print("\nMissing values:")
print(df.isnull().sum())


# --------------------------------------------------
# SAVE DATASET
# --------------------------------------------------

output_dir = os.path.join(
    "data",
    "processed",
    "ml"
)

os.makedirs(output_dir, exist_ok=True)

output_file = os.path.join(
    output_dir,
    "monthly_vessel_activity.csv"
)

df.to_csv(output_file, index=False)

print("\nDataset saved successfully:")
print(output_file)
