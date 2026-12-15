import os
import json
import requests
from dotenv import load_dotenv


# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..")
)

ENV_FILE = os.path.join(
    BASE_DIR,
    "config",
    ".env"
)

OUTPUT_DIR = os.path.join(
    BASE_DIR,
    "data",
    "raw",
    "gfw",
    "port_activity"
)

OUTPUT_FILE = os.path.join(
    OUTPUT_DIR,
    "gfw_port_visits_test.json"
)

load_dotenv(ENV_FILE)

GFW_API_KEY = os.getenv("GFW_API_KEY")

if not GFW_API_KEY:
    raise ValueError(
        "GFW_API_KEY not found in config/.env"
    )


# ============================================================
# TEST CONFIGURATION
# ============================================================

API_URL = (
    "https://gateway.api.globalfishingwatch.org"
    "/v3/events"
)

DATASET = (
    "public-global-port-visits-events:latest"
)

# Known vessel from GFW Port Visit API example
TEST_VESSEL_ID = (
    "914f83946-6af4-04c6-4974-44a203a87952"
)

START_DATE = "2023-01-01T00:00:00.000Z"
END_DATE = "2024-01-01T00:00:00.000Z"

LIMIT = 10
OFFSET = 0

# ============================================================
# CREATE OUTPUT DIRECTORY
# ============================================================

os.makedirs(
    OUTPUT_DIR,
    exist_ok=True
)


# ============================================================
# REQUEST PARAMETERS
# ============================================================

params = {
    "datasets[0]": DATASET,
    "vessels[0]": TEST_VESSEL_ID,
    "limit": LIMIT,
    "offset": OFFSET,
}


headers = {
    "Authorization": f"Bearer {GFW_API_KEY}",
    "Accept": "application/json",
}


# ============================================================
# API REQUEST
# ============================================================

print("=" * 70)
print("GFW PORT ACTIVITY API TEST")
print("=" * 70)

print(f"\nDataset:")
print(DATASET)

print(f"\nVessel ID:")
print(TEST_VESSEL_ID)

print(f"\nDate range:")
print(f"{START_DATE} → {END_DATE}")

print("\nSending API request...")


try:

    response = requests.get(
        API_URL,
        params=params,
        headers=headers,
        timeout=180
    )

except requests.RequestException as error:

    print("\nAPI REQUEST FAILED")
    print(error)

    raise SystemExit(1)


# ============================================================
# RESPONSE STATUS
# ============================================================

print(f"\nHTTP Status Code: {response.status_code}")


if response.status_code != 200:

    print("\nAPI ERROR RESPONSE:")

    try:
        print(
            json.dumps(
                response.json(),
                indent=2
            )
        )

    except Exception:
        print(response.text)

    raise SystemExit(1)


# ============================================================
# PARSE RESPONSE
# ============================================================

data = response.json()

entries = data.get(
    "entries",
    []
)

total = data.get(
    "total",
    0
)

next_offset = data.get(
    "nextOffset"
)


# ============================================================
# SAVE RAW RESPONSE
# ============================================================

with open(
    OUTPUT_FILE,
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        data,
        file,
        indent=2
    )


# ============================================================
# DISPLAY RESULTS
# ============================================================

print("\nAPI REQUEST SUCCESSFUL")

print(f"\nTotal matching port visits: {total:,}")

print(
    f"Returned records: {len(entries):,}"
)

print(
    f"Next offset: {next_offset}"
)

print(
    f"\nRaw response saved to:"
)

print(OUTPUT_FILE)


# ============================================================
# INSPECT FIRST RECORD
# ============================================================

if not entries:

    print("\nNo port visits returned for this vessel/date range.")

    raise SystemExit(0)


print("\n" + "=" * 70)
print("FIRST PORT VISIT RECORD")
print("=" * 70)

print(
    json.dumps(
        entries[0],
        indent=2
    )
)


# ============================================================
# DISPLAY IMPORTANT FIELDS
# ============================================================

first = entries[0]

print("\n" + "=" * 70)
print("AVAILABLE TOP-LEVEL FIELDS")
print("=" * 70)

for field in first.keys():

    print(f"  - {field}")


print("\n" + "=" * 70)
print("PORT VISIT TEST COMPLETE")
print("=" * 70)