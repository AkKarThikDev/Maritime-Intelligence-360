
import os
import joblib
import numpy as np
import pandas as pd

# --------------------------------------------------
# LOAD TRAINED MODEL AND HISTORICAL DATA
# --------------------------------------------------

model = joblib.load(
    "models/best_activity_forecast_model.pkl"
)

df = pd.read_csv(
    "data/processed/ml/monthly_vessel_activity.csv"
)

df["Month_Start"] = pd.to_datetime(df["Month_Start"])

df = df.sort_values("Month_Start").reset_index(drop=True)

target = "Total_Activity_Hours"

history = df[target].astype(float).tolist()

last_date = df["Month_Start"].max()

# --------------------------------------------------
# GENERATE SIX-MONTH FORECAST
# --------------------------------------------------

forecasts = []

for step in range(1, 7):

    next_date = last_date + pd.DateOffset(months=step)

    lag_1 = history[-1]
    lag_2 = history[-2]
    lag_3 = history[-3]
    lag_6 = history[-6]
    lag_12 = history[-12]

    rolling_mean_3 = np.mean(history[-3:])
    rolling_mean_6 = np.mean(history[-6:])

    features = pd.DataFrame([{
        "Month": next_date.month,
        "Quarter": next_date.quarter,
        "Time_Index": len(history),
        "Lag_1": lag_1,
        "Lag_2": lag_2,
        "Lag_3": lag_3,
        "Lag_6": lag_6,
        "Lag_12": lag_12,
        "Rolling_Mean_3": rolling_mean_3,
        "Rolling_Mean_6": rolling_mean_6
    }])

    prediction = float(model.predict(features)[0])

    prediction = max(0, prediction)

    forecasts.append({
        "Forecast_Month": next_date.strftime("%Y-%m-%d"),
        "Predicted_Activity_Hours": round(prediction, 2)
    })

    # Use this prediction as history for the next month
    history.append(prediction)


# --------------------------------------------------
# SAVE FORECAST
# --------------------------------------------------

forecast_df = pd.DataFrame(forecasts)

os.makedirs("reports/ml", exist_ok=True)

output_file = "reports/ml/activity_forecast_6_months.csv"

forecast_df.to_csv(output_file, index=False)

print("\nSIX-MONTH MARITIME ACTIVITY FORECAST")
print("=" * 60)

print(forecast_df.to_string(index=False))

print("\nForecast saved:", output_file)
