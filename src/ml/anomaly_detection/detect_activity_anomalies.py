
import os
import numpy as np
import pandas as pd

from sklearn.ensemble import IsolationForest

from src.ml.database_connection import get_mysql_connection


# =====================================================
# 1. EXTRACT DAILY ACTIVITY FROM MYSQL
# =====================================================

connection = get_mysql_connection()

query = """
SELECT
    d.Date AS Activity_Date,
    COUNT(*) AS Total_Activity_Records,
    COUNT(DISTINCT f.VesselKey) AS Unique_Vessels,
    ROUND(SUM(f.hours), 2) AS Total_Activity_Hours

FROM fact_vessel_activity f

INNER JOIN dim_date d
    ON f.DateKey = d.DateKey

GROUP BY d.Date

ORDER BY d.Date
"""

df = pd.read_sql(query, connection)

connection.close()

print("\nDaily activity records:", len(df))


# =====================================================
# 2. PREPARE FEATURES
# =====================================================

features = [
    "Total_Activity_Records",
    "Unique_Vessels",
    "Total_Activity_Hours"
]

X = df[features].astype(float)

# Log transformation reduces the influence of
# extremely large values.
X = np.log1p(X)


# =====================================================
# 3. TRAIN ISOLATION FOREST
# =====================================================

model = IsolationForest(
    n_estimators=200,
    contamination=0.03,
    random_state=42
)

model.fit(X)

df["Anomaly_Label"] = model.predict(X)

df["Anomaly_Status"] = df["Anomaly_Label"].map({
    1: "Normal",
    -1: "Anomaly"
})

df["Anomaly_Score"] = model.decision_function(X)


# =====================================================
# 4. DISPLAY RESULTS
# =====================================================

anomalies = df[
    df["Anomaly_Status"] == "Anomaly"
].copy()

print("\nANOMALY DETECTION SUMMARY")
print("=" * 60)

print("Total days:", len(df))
print("Normal days:", (df["Anomaly_Label"] == 1).sum())
print("Anomalous days:", len(anomalies))

print("\nTOP ANOMALOUS DAYS")

print(
    anomalies.sort_values("Anomaly_Score")
    .head(15)
    .to_string(index=False)
)


# =====================================================
# 5. SAVE RESULTS
# =====================================================

os.makedirs("reports/ml", exist_ok=True)

output_file = "reports/ml/daily_activity_anomalies.csv"

df.to_csv(output_file, index=False)

print("\nAll daily results saved:", output_file)


# =====================================================
# 6. SAVE RESULTS TO MYSQL
# =====================================================

connection = get_mysql_connection()
cursor = connection.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS ml_activity_anomalies (

    AnomalyKey BIGINT AUTO_INCREMENT PRIMARY KEY,

    Activity_Date DATE NOT NULL,

    Total_Activity_Records INT NOT NULL,

    Unique_Vessels INT NOT NULL,

    Total_Activity_Hours DECIMAL(15,2) NOT NULL,

    Anomaly_Label INT NOT NULL,

    Anomaly_Status VARCHAR(20) NOT NULL,

    Anomaly_Score DECIMAL(12,8) NOT NULL,

    Model_Name VARCHAR(100) NOT NULL,

    Generated_At TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    UNIQUE KEY unique_activity_date (Activity_Date)
)
""")

cursor.execute("DELETE FROM ml_activity_anomalies")

insert_sql = """
INSERT INTO ml_activity_anomalies (
    Activity_Date,
    Total_Activity_Records,
    Unique_Vessels,
    Total_Activity_Hours,
    Anomaly_Label,
    Anomaly_Status,
    Anomaly_Score,
    Model_Name
)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
"""

records = [
    (
        row.Activity_Date,
        int(row.Total_Activity_Records),
        int(row.Unique_Vessels),
        float(row.Total_Activity_Hours),
        int(row.Anomaly_Label),
        row.Anomaly_Status,
        float(row.Anomaly_Score),
        "Isolation Forest"
    )
    for row in df.itertuples(index=False)
]

cursor.executemany(insert_sql, records)

connection.commit()

print("\nRecords inserted into ml_activity_anomalies:", len(records))

cursor.close()
connection.close()

print("\nAnomaly detection pipeline completed successfully.")
