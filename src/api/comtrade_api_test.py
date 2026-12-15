import os
import requests
from dotenv import load_dotenv

# ---------------------------------------------------------
# LOAD ENVIRONMENT
# ---------------------------------------------------------

load_dotenv("config/.env")

API_KEY = os.getenv("COMTRADE_API_KEY")

if not API_KEY:
    raise ValueError("COMTRADE_API_KEY not found in config/.env")

# ---------------------------------------------------------
# TEST PARAMETERS
# ---------------------------------------------------------

BASE_URL = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"

params = {
    "period": "2025",
    "reporterCode": "699",      # India
    "cmdCode": "2709",          # Crude petroleum
    "flowCode": "X",            # Exports
    "partnerCode": "0",         # World
    "partner2Code": "0",
    "customsCode": "C00",
    "motCode": "0",
    "maxRecords": 500
}

headers = {
    "Ocp-Apim-Subscription-Key": API_KEY
}

# ---------------------------------------------------------
# API REQUEST
# ---------------------------------------------------------

print("=" * 70)
print("UN COMTRADE API TEST")
print("=" * 70)

print("Year       :", params["period"])
print("Reporter   : India")
print("Partner    : World")
print("Commodity  : HS 2709")
print("Flow       : Exports")
print()

print("Sending request...")

response = requests.get(
    BASE_URL,
    params=params,
    headers=headers,
    timeout=60
)

print("Status Code:", response.status_code)

# ---------------------------------------------------------
# RESPONSE
# ---------------------------------------------------------

if response.status_code != 200:
    print("\nAPI REQUEST FAILED")
    print("Response:")
    print(response.text[:2000])
    raise SystemExit(1)

data = response.json()

print("\nAPI REQUEST SUCCESSFUL")
print("Top-level keys:", list(data.keys()))

# ---------------------------------------------------------
# DATASET
# ---------------------------------------------------------

dataset = data.get("data", [])

print("Records returned:", len(dataset))

if dataset:

    print("\nFirst record:")
    print("-" * 70)

    first = dataset[0]

    for key, value in first.items():
        print(f"{key:30} : {value}")

else:
    print("\nNo records returned.")

print("=" * 70)
print("TEST COMPLETE")
print("=" * 70)