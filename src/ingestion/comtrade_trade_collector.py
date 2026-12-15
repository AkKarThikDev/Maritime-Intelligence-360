import os
import json
import time
import requests
from pathlib import Path
from dotenv import load_dotenv


# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

ENV_PATH = PROJECT_ROOT / "config" / ".env"
OUTPUT_DIR = PROJECT_ROOT / "data" / "raw" / "trade"
OUTPUT_FILE = OUTPUT_DIR / "comtrade_india_trade_bilateral_raw.json"

load_dotenv(ENV_PATH)

API_KEY = os.getenv("COMTRADE_API_KEY")

if not API_KEY:
    raise RuntimeError("COMTRADE_API_KEY not found in config/.env")


API_URL = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"

REPORTER_CODE = "699"       # India
PARTNER2_CODE = "0"
CUSTOMS_CODE = "C00"
MOT_CODE = "0"

YEARS = [2022, 2023, 2024, 2025]

# India’s major maritime/trade partners
PARTNERS = {
    "784": "United Arab Emirates",
    "156": "China",
    "842": "United States",
    "682": "Saudi Arabia",
    "702": "Singapore",
    "528": "Netherlands",
    "392": "Japan",
    "410": "South Korea",
    "360": "Indonesia",
    "036": "Australia",
    "634": "Qatar",
    "414": "Kuwait",
    "512": "Oman",
    "276": "Germany",
    "826": "United Kingdom",
}

# HS2 commodities
COMMODITIES = {
    "10": "Cereals",
    "12": "Oil seeds",
    "15": "Animal or vegetable fats and oils",
    "27": "Mineral fuels",
    "29": "Organic chemicals",
    "31": "Fertilizers",
    "39": "Plastics",
    "72": "Iron and steel",
    "73": "Articles of iron or steel",
    "84": "Machinery",
    "85": "Electrical machinery",
    "86": "Railway equipment",
    "87": "Vehicles",
    "88": "Aircraft",
    "89": "Ships and boats",
}

FLOW_CODES = "X,M"

MAX_RECORDS = 500
TIMEOUT = 60
MAX_RETRIES = 4
RETRY_DELAY = 5
REQUEST_DELAY = 1


# ============================================================
# API REQUEST
# ============================================================

def fetch_trade(year, partner_code):

    params = {
        "period": str(year),
        "reporterCode": REPORTER_CODE,
        "partnerCode": partner_code,
        "partner2Code": PARTNER2_CODE,
        "cmdCode": ",".join(COMMODITIES.keys()),
        "flowCode": FLOW_CODES,
        "customsCode": CUSTOMS_CODE,
        "motCode": MOT_CODE,
        "maxRecords": MAX_RECORDS,
    }

    headers = {
        "Ocp-Apim-Subscription-Key": API_KEY
    }

    for attempt in range(1, MAX_RETRIES + 1):

        try:

            response = requests.get(
                API_URL,
                params=params,
                headers=headers,
                timeout=TIMEOUT
            )

            if response.status_code == 200:

                data = response.json()

                return data

            elif response.status_code == 429:

                print(
                    f"    ⚠️ 429 rate limit "
                    f"(attempt {attempt}/{MAX_RETRIES})"
                )

            else:

                print(
                    f"    ⚠️ HTTP {response.status_code} "
                    f"(attempt {attempt}/{MAX_RETRIES})"
                )

        except requests.exceptions.Timeout:

            print(
                f"    ⚠️ Timeout "
                f"(attempt {attempt}/{MAX_RETRIES})"
            )

        except requests.exceptions.RequestException as e:

            print(
                f"    ⚠️ Request error: {e} "
                f"(attempt {attempt}/{MAX_RETRIES})"
            )

        if attempt < MAX_RETRIES:

            time.sleep(RETRY_DELAY)

    return None


# ============================================================
# MAIN COLLECTION
# ============================================================

def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    all_records = []

    total_requests = len(PARTNERS) * len(YEARS)
    request_number = 0
    failed_requests = []

    print("=" * 70)
    print("UN COMTRADE BILATERAL TRADE COLLECTION")
    print("=" * 70)

    print(f"Reporter       : India ({REPORTER_CODE})")
    print(f"Partners       : {len(PARTNERS)}")
    print(f"Years          : {YEARS}")
    print(f"Commodities    : {len(COMMODITIES)} HS2")
    print("Flows          : Import + Export")
    print(f"API requests   : {total_requests}")
    print(f"Expected rows  : ~{total_requests * len(COMMODITIES) * 2:,}")
    print()

    start_time = time.time()

    # --------------------------------------------------------
    # COLLECTION LOOP
    # --------------------------------------------------------

    for partner_code, partner_name in PARTNERS.items():

        print()
        print("-" * 70)
        print(f"PARTNER: {partner_name} ({partner_code})")
        print("-" * 70)

        for year in YEARS:

            request_number += 1

            print(
                f"[{request_number}/{total_requests}] "
                f"{year} | India ↔ {partner_name}"
            )

            data = fetch_trade(
                year,
                partner_code
            )

            if data is None:

                print("    ❌ FAILED")

                failed_requests.append({
                    "year": year,
                    "partnerCode": partner_code,
                    "partnerName": partner_name
                })

                continue

            records = data.get("data", [])

            print(
                f"    ✅ Records received: {len(records)}"
            )

            # Add useful metadata without removing
            # original Comtrade fields
            for record in records:

                record["_partnerName"] = partner_name
                record["_commodityName"] = COMMODITIES.get(
                    str(record.get("cmdCode")),
                    "UNKNOWN"
                )

            all_records.extend(records)

            time.sleep(REQUEST_DELAY)

    # --------------------------------------------------------
    # SAVE RAW DATA
    # --------------------------------------------------------

    output = {
        "metadata": {
            "source": "UN Comtrade",
            "reporter": "India",
            "reporterCode": REPORTER_CODE,
            "years": YEARS,
            "partners": PARTNERS,
            "commodities": COMMODITIES,
            "flows": {
                "X": "Export",
                "M": "Import"
            },
            "total_requests": total_requests,
            "successful_requests": (
                total_requests - len(failed_requests)
            ),
            "failed_requests": len(failed_requests),
        },
        "data": all_records
    }

    with open(
        OUTPUT_FILE,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            output,
            f,
            indent=2,
            ensure_ascii=False
        )

    elapsed = time.time() - start_time

    # --------------------------------------------------------
    # FINAL VALIDATION
    # --------------------------------------------------------

    print()
    print("=" * 70)
    print("COLLECTION COMPLETE")
    print("=" * 70)

    print(f"Total requests       : {total_requests}")
    print(
        f"Successful requests : "
        f"{total_requests - len(failed_requests)}"
    )
    print(
        f"Failed requests     : "
        f"{len(failed_requests)}"
    )
    print(f"Total records        : {len(all_records):,}")
    print(f"Elapsed time         : {elapsed / 60:.2f} minutes")
    print(f"Output               : {OUTPUT_FILE}")

    # --------------------------------------------------------
    # RECORD BREAKDOWN
    # --------------------------------------------------------

    if all_records:

        years_found = sorted(
            set(
                r.get("refYear")
                for r in all_records
            )
        )

        partners_found = sorted(
            set(
                r.get("partnerCode")
                for r in all_records
            )
        )

        commodities_found = sorted(
            set(
                str(r.get("cmdCode"))
                for r in all_records
            )
        )

        flows_found = sorted(
            set(
                r.get("flowCode")
                for r in all_records
            )
        )

        print()
        print("DATA COVERAGE")
        print("-" * 70)

        print(f"Years              : {years_found}")
        print(f"Partners           : {len(partners_found)}")
        print(f"Commodities        : {len(commodities_found)}")
        print(f"Flows              : {flows_found}")

    # --------------------------------------------------------
    # FAILED REQUESTS
    # --------------------------------------------------------

    if failed_requests:

        print()
        print("FAILED REQUESTS")
        print("-" * 70)

        for item in failed_requests:

            print(
                f"{item['year']} | "
                f"{item['partnerName']} "
                f"({item['partnerCode']})"
            )

    else:

        print()
        print("ALL REQUESTS COMPLETED SUCCESSFULLY ✅")


if __name__ == "__main__":
    main()