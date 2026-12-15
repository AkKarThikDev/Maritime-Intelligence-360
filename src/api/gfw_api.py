import os
import requests
from dotenv import load_dotenv

# Load API key
load_dotenv("config/.env")

GFW_API_KEY = os.getenv("GFW_API_KEY")

if not GFW_API_KEY:
    print("GFW API token was NOT found.")
    exit()

print("GFW API token loaded successfully.")


# GFW Vessel API
URL = "https://gateway.api.globalfishingwatch.org/v3/vessels/search"

headers = {
    "Authorization": f"Bearer {GFW_API_KEY}"
}

# Use the dataset format shown in GFW's official API examples
params = [
    ("query", "412331038"),
    ("datasets[0]", "public-global-vessel-identity:latest"),
    ("includes[0]", "MATCH_CRITERIA"),
    ("includes[1]", "OWNERSHIP"),
]

response = requests.get(
    URL,
    headers=headers,
    params=params
)

print("Status Code:", response.status_code)
print("Response:")

try:
    print(response.json())
except:
    print(response.text)