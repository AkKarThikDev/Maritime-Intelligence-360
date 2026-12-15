
import os
import joblib
import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


# =====================================================
# LOAD DATA
# =====================================================

DATA_PATH = "data/processed/ml/monthly_vessel_activity.csv"

df = pd.read_csv(DATA_PATH)

df["Month_Start"] = pd.to_datetime(df["Month_Start"])

df = df.sort_values("Month_Start").reset_index(drop=True)

target = "Total_Activity_Hours"


# =====================================================
# FEATURE ENGINEERING
# =====================================================

df["Month"] = df["MonthNumber"]
df["Quarter"] = df["Month_Start"].dt.quarter
df["Time_Index"] = np.arange(len(df))

for lag in [1, 2, 3, 6, 12]:
    df[f"Lag_{lag}"] = df[target].shift(lag)

df["Rolling_Mean_3"] = df[target].shift(1).rolling(3).mean()
df["Rolling_Mean_6"] = df[target].shift(1).rolling(6).mean()

df = df.dropna().reset_index(drop=True)

features = [
    "Month",
    "Quarter",
    "Time_Index",
    "Lag_1",
    "Lag_2",
    "Lag_3",
    "Lag_6",
    "Lag_12",
    "Rolling_Mean_3",
    "Rolling_Mean_6"
]

X = df[features]
y = df[target]


# =====================================================
# CHRONOLOGICAL TRAIN / TEST SPLIT
# =====================================================

split_index = int(len(df) * 0.80)

X_train = X.iloc[:split_index]
X_test = X.iloc[split_index:]

y_train = y.iloc[:split_index]
y_test = y.iloc[split_index:]

print("Training observations:", len(X_train))
print("Testing observations:", len(X_test))


# =====================================================
# MODEL COMPARISON
# =====================================================

models = {
    "Linear Regression": LinearRegression(),

    "Random Forest": RandomForestRegressor(
        n_estimators=200,
        max_depth=5,
        min_samples_leaf=2,
        random_state=42,
        n_jobs=-1
    ),

    "Gradient Boosting": GradientBoostingRegressor(
        n_estimators=100,
        learning_rate=0.05,
        max_depth=2,
        random_state=42
    )
}

results = []
trained_models = {}

for name, model in models.items():

    model.fit(X_train, y_train)

    predictions = model.predict(X_test)

    mae = mean_absolute_error(y_test, predictions)
    rmse = np.sqrt(mean_squared_error(y_test, predictions))
    r2 = r2_score(y_test, predictions)

    results.append({
        "Model": name,
        "MAE": mae,
        "RMSE": rmse,
        "R2": r2
    })

    trained_models[name] = model

    print(f"\n{name}")
    print("MAE:", round(mae, 2))
    print("RMSE:", round(rmse, 2))
    print("R2:", round(r2, 4))


# =====================================================
# SELECT BEST MODEL
# =====================================================

results_df = pd.DataFrame(results)

results_df = results_df.sort_values("MAE")

best_name = results_df.iloc[0]["Model"]
best_model = trained_models[best_name]

print("\nMODEL COMPARISON")
print(results_df.to_string(index=False))

print("\nBEST MODEL:", best_name)


# =====================================================
# SAVE MODEL AND RESULTS
# =====================================================

os.makedirs("models", exist_ok=True)
os.makedirs("reports/ml", exist_ok=True)

joblib.dump(
    best_model,
    "models/best_activity_forecast_model.pkl"
)

results_df.to_csv(
    "reports/ml/activity_forecast_model_comparison.csv",
    index=False
)

test_results = pd.DataFrame({
    "Month_Start": df.loc[X_test.index, "Month_Start"].values,
    "Actual_Activity_Hours": y_test.values,
    "Predicted_Activity_Hours": best_model.predict(X_test)
})

test_results.to_csv(
    "reports/ml/activity_forecast_test_results.csv",
    index=False
)

print("\nModel saved successfully.")
print("Forecast evaluation results saved.")
