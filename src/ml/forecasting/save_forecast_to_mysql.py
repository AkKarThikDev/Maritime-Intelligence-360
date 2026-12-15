
import pandas as pd

from src.ml.database_connection import get_mysql_connection


# --------------------------------------------------
# LOAD FORECAST
# --------------------------------------------------

forecast = pd.read_csv(
    "reports/ml/activity_forecast_6_months.csv"
)

forecast["Forecast_Month"] = pd.to_datetime(
    forecast["Forecast_Month"]
).dt.date

connection = get_mysql_connection()
cursor = connection.cursor()


# --------------------------------------------------
# CREATE FORECAST TABLE
# --------------------------------------------------

create_table_sql = """
CREATE TABLE IF NOT EXISTS ml_activity_forecast (
    ForecastKey INT AUTO_INCREMENT PRIMARY KEY,
    Forecast_Month DATE NOT NULL,
    Predicted_Activity_Hours DECIMAL(15,2) NOT NULL,
    Model_Name VARCHAR(100) NOT NULL,
    Generated_At TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
"""

cursor.execute(create_table_sql)


# --------------------------------------------------
# REFRESH FORECAST RECORDS
# --------------------------------------------------

cursor.execute("DELETE FROM ml_activity_forecast")

insert_sql = """
INSERT INTO ml_activity_forecast (
    Forecast_Month,
    Predicted_Activity_Hours,
    Model_Name
)
VALUES (%s, %s, %s)
"""

records = [
    (
        row["Forecast_Month"],
        float(row["Predicted_Activity_Hours"]),
        "Random Forest"
    )
    for _, row in forecast.iterrows()
]

cursor.executemany(insert_sql, records)

connection.commit()


# --------------------------------------------------
# VERIFY INSERTION
# --------------------------------------------------

cursor.execute("""
SELECT
    Forecast_Month,
    Predicted_Activity_Hours,
    Model_Name
FROM ml_activity_forecast
ORDER BY Forecast_Month
""")

for row in cursor.fetchall():
    print(row)

print("\nForecast successfully saved to MySQL.")

cursor.close()
connection.close()
