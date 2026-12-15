import os
import json
import requests
import pandas as pd

from pathlib import Path
from dotenv import load_dotenv


# --------------------------------------------------
# 1. Find project root
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]


# --------------------------------------------------
# 2. Load API token
# --------------------------------------------------

load_dotenv(PROJECT_ROOT / "config" / ".env")

GFW_API_KEY = os.getenv("GFW_API_KEY")

if not GFW_API_KEY:
    raise ValueError("GFW API token was not found.")


# --------------------------------------------------
# 3. GFW API endpoint
# --------------------------------------------------

URL = "https://gateway.api.globalfishingwatch.org/v3/vessels/search"


headers = {
    "Authorization": f"Bearer {GFW_API_KEY}"
}


# --------------------------------------------------
# 4. API parameters
# --------------------------------------------------

params = [
    ("query", "412331038"),
    ("datasets[0]", "public-global-vessel-identity:v4.0"),
    ("includes[0]", "MATCH_CRITERIA"),
    ("includes[1]", "OWNERSHIP"),
    ("limit", "30"),
]


# --------------------------------------------------
# 5. Send request
# --------------------------------------------------

print("Requesting vessel data from Global Fishing Watch...")

response = requests.get(
    URL,
    headers=headers,
    params=params,
    timeout=60
)


# --------------------------------------------------
# 6. Check response
# --------------------------------------------------

print("Status Code:", response.status_code)

response.raise_for_status()

data = response.json()

print("Number of entries:", len(data.get("entries", [])))


# --------------------------------------------------
# 7. Create output folder
# --------------------------------------------------

output_dir = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "gfw"
    / "vessels"
)

output_dir.mkdir(
    parents=True,
    exist_ok=True
)


# --------------------------------------------------
# 8. Save original API response
# --------------------------------------------------

raw_json_file = output_dir / "gfw_vessels_test.json"

with open(raw_json_file, "w", encoding="utf-8") as file:
    json.dump(data, file, indent=2)


print("Raw JSON saved to:")
print(raw_json_file)


# --------------------------------------------------
# 9. Extract useful vessel information
# --------------------------------------------------

rows = []

for entry in data.get("entries", []):

    registry_info = entry.get("registryInfo") or [{}]
    self_reported = entry.get("selfReportedInfo") or [{}]
    registry_owners = entry.get("registryOwners") or [{}]
    combined_sources = entry.get("combinedSourcesInfo") or [{}]

    registry = registry_info[0]
    self_data = self_reported[0]
    owner = registry_owners[0]
    combined = combined_sources[0]

    geartypes = combined.get("geartypes") or []
    shiptypes = combined.get("shiptypes") or []

    gear_type = (
        geartypes[0].get("name")
        if geartypes
        else None
    )

    ship_type = (
        shiptypes[0].get("name")
        if shiptypes
        else None
    )

    row = {
        "vessel_id": combined.get("vesselId"),

        "ssvid": (
            registry.get("ssvid")
            or self_data.get("ssvid")
        ),

        "imo": (
            registry.get("imo")
            or self_data.get("imo")
        ),

        "vessel_name": (
            registry.get("shipname")
            or self_data.get("shipname")
        ),

        "flag": (
            registry.get("flag")
            or self_data.get("flag")
        ),

        "callsign": (
            registry.get("callsign")
            or self_data.get("callsign")
        ),

        "length_m": registry.get("lengthM"),

        "tonnage_gt": registry.get("tonnageGt"),

        "gear_type": gear_type,

        "ship_type": ship_type,

        "owner": owner.get("name"),

        "transmission_date_from": (
            self_data.get("transmissionDateFrom")
        ),

        "transmission_date_to": (
            self_data.get("transmissionDateTo")
        )
    }

    rows.append(row)


# --------------------------------------------------
# 10. Create Pandas DataFrame
# --------------------------------------------------

df = pd.DataFrame(rows)


# --------------------------------------------------
# 11. Save CSV
# --------------------------------------------------

csv_file = output_dir / "gfw_vessels_test.csv"

df.to_csv(
    csv_file,
    index=False
)


# --------------------------------------------------
# 12. Display result
# --------------------------------------------------

print("\nVessel Data:")
print(df)

print("\nCSV saved to:")
print(csv_file)

print("\nCollection completed successfully.")