import os
import json
import time
import requests
import pandas as pd

from pathlib import Path
from dotenv import load_dotenv


# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

ENV_PATH = (
    PROJECT_ROOT
    / "config"
    / ".env"
)

VESSEL_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "dimensions"
    / "dim_vessel.csv"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "gfw"
    / "port_activity"
    / "vessel_test"
)

OUTPUT_FILE = (
    OUTPUT_DIR
    / "port_activity_test_all.json"
)

API_URL = (
    "https://gateway.api.globalfishingwatch.org/v3/events"
)

DATASET = (
    "public-global-port-visits-events:latest"
)

START_DATE = "2022-01-01"

END_DATE = "2026-01-01"


# ============================================================
# STAGE-A PAGINATION SETTINGS
# ============================================================

TEST_VESSEL_COUNT = 50

PAGE_LIMIT = 100

MAX_RETRIES = 3

RETRY_DELAY = 5

TIMEOUT = 180

MAX_PAGES = 1000


# ============================================================
# LOAD API KEY
# ============================================================

load_dotenv(ENV_PATH)

API_KEY = os.getenv(
    "GFW_API_KEY"
)

if not API_KEY:

    raise RuntimeError(
        "GFW_API_KEY was not found.\n"
        f"Expected .env file at:\n{ENV_PATH}"
    )


# ============================================================
# START
# ============================================================

print("=" * 70)
print("GFW PORT ACTIVITY — STAGE A FULL PAGINATION VALIDATION")
print("=" * 70)

print(
    f"Project root : {PROJECT_ROOT}"
)

print(
    f"Vessel file  : {VESSEL_FILE}"
)

print(
    f"Output file  : {OUTPUT_FILE}"
)

print()


# ============================================================
# LOAD VESSEL DIMENSION
# ============================================================

if not VESSEL_FILE.exists():

    raise FileNotFoundError(
        "dim_vessel.csv not found:\n"
        f"{VESSEL_FILE}"
    )


df_vessels = pd.read_csv(
    VESSEL_FILE
)

print(
    f"Total vessels available: "
    f"{len(df_vessels):,}"
)


# ============================================================
# FIND VESSEL ID COLUMN
# ============================================================

possible_columns = [
    "VesselID",
    "VesselId",
    "vesselId",
    "vessel_id",
    "VesselKey"
]

vessel_column = None

for column in possible_columns:

    if column in df_vessels.columns:

        vessel_column = column
        break


if vessel_column is None:

    raise RuntimeError(
        "Could not identify the vessel ID column.\n"
        f"Available columns:\n"
        f"{list(df_vessels.columns)}"
    )


print(
    f"Vessel ID column: "
    f"{vessel_column}"
)


# ============================================================
# SELECT SAME 50 TEST VESSELS
# ============================================================

vessel_ids = (
    df_vessels[vessel_column]
    .dropna()
    .astype(str)
    .str.strip()
    .replace("", pd.NA)
    .dropna()
    .drop_duplicates()
    .head(TEST_VESSEL_COUNT)
    .tolist()
)


if not vessel_ids:

    raise RuntimeError(
        "No valid vessel IDs were found."
    )


if len(vessel_ids) != TEST_VESSEL_COUNT:

    raise RuntimeError(
        f"Expected {TEST_VESSEL_COUNT} test vessels "
        f"but found {len(vessel_ids)}."
    )


print(
    f"Test vessels selected: "
    f"{len(vessel_ids)}"
)

print()

print(
    "Sample vessel IDs:"
)

for vessel_id in vessel_ids[:10]:

    print(
        f"  {vessel_id}"
    )

print()


# ============================================================
# CREATE OUTPUT DIRECTORY
# ============================================================

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# ============================================================
# API HEADERS
# ============================================================

headers = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json",
    "Accept": "application/json"
}


# ============================================================
# BUILD POST REQUEST BODY
# ============================================================

request_body = {
    "datasets": [
        DATASET
    ],

    "startDate": START_DATE,

    "endDate": END_DATE,

    "vessels": vessel_ids
}


# ============================================================
# DISPLAY CONFIGURATION
# ============================================================

print("=" * 70)
print("PAGINATION CONFIGURATION")
print("=" * 70)

print(
    f"Dataset       : {DATASET}"
)

print(
    f"Start date    : {START_DATE}"
)

print(
    f"End date      : {END_DATE}"
)

print(
    f"Test vessels  : {len(vessel_ids)}"
)

print(
    f"Page size     : {PAGE_LIMIT}"
)

print(
    f"Maximum pages : {MAX_PAGES}"
)

print(
    "HTTP method   : POST"
)

print()


# ============================================================
# PAGINATION VARIABLES
# ============================================================

all_entries = []

offset = 0

page_number = 0

reported_total = None

seen_offsets = set()


# ============================================================
# PAGINATION LOOP
# ============================================================

while True:

    page_number += 1

    if page_number > MAX_PAGES:

        raise RuntimeError(
            f"Maximum page limit of {MAX_PAGES} "
            "was reached."
        )


    # --------------------------------------------------------
    # LOOP PROTECTION
    # --------------------------------------------------------

    if offset in seen_offsets:

        raise RuntimeError(
            f"Pagination loop detected. "
            f"Offset {offset} was already requested."
        )

    seen_offsets.add(offset)


    # --------------------------------------------------------
    # REQUEST
    # --------------------------------------------------------

    print("-" * 70)

    print(
        f"PAGE {page_number}"
    )

    print(
        f"Requesting offset={offset}, "
        f"limit={PAGE_LIMIT}"
    )


    response = None


    for attempt in range(
        1,
        MAX_RETRIES + 1
    ):

        print(
            f"API request attempt "
            f"{attempt}/{MAX_RETRIES}..."
        )


        try:

            response = requests.post(
                API_URL,
                headers=headers,
                params={
                    "offset": offset,
                    "limit": PAGE_LIMIT
                },
                json=request_body,
                timeout=TIMEOUT
            )


            print(
                f"HTTP status: "
                f"{response.status_code}"
            )


            # ------------------------------------------------
            # SUCCESS
            # ------------------------------------------------

            if response.status_code in (200, 201):

                break


            # ------------------------------------------------
            # ERROR
            # ------------------------------------------------

            print()

            print(
                "Response:"
            )

            print(
                response.text[:3000]
            )


        except requests.exceptions.Timeout:

            print(
                "Request timed out."
            )


        except requests.exceptions.RequestException as error:

            print(
                f"Request error: "
                f"{error}"
            )


        # ----------------------------------------------------
        # RETRY
        # ----------------------------------------------------

        if attempt < MAX_RETRIES:

            print(
                f"Waiting {RETRY_DELAY} "
                f"seconds before retry..."
            )

            time.sleep(
                RETRY_DELAY
            )


    # ========================================================
    # VALIDATE HTTP RESPONSE
    # ========================================================

    if response is None:

        raise RuntimeError(
            "No response received from GFW API."
        )


    if response.status_code not in (200, 201):

        raise RuntimeError(
            "GFW API request failed.\n"
            f"Page: {page_number}\n"
            f"Offset: {offset}\n"
            f"HTTP status: {response.status_code}\n"
            f"Response: {response.text[:3000]}"
        )


    # ========================================================
    # PARSE JSON
    # ========================================================

    try:

        data = response.json()

    except ValueError as error:

        raise RuntimeError(
            "GFW API returned invalid JSON.\n"
            f"Page: {page_number}\n"
            f"Offset: {offset}\n"
            f"Response: {response.text[:3000]}"
        ) from error


    # ========================================================
    # READ PAGINATION INFORMATION
    # ========================================================

    page_total = data.get(
        "total"
    )

    page_limit = data.get(
        "limit"
    )

    page_offset = data.get(
        "offset"
    )

    page_next_offset = data.get(
        "nextOffset"
    )

    entries = data.get(
        "entries",
        []
    )


    # --------------------------------------------------------
    # TOTAL CONSISTENCY
    # --------------------------------------------------------

    if reported_total is None:

        reported_total = page_total

    elif page_total != reported_total:

        raise RuntimeError(
            "API total changed between pages.\n"
            f"Previous total: {reported_total}\n"
            f"Current total : {page_total}"
        )


    # ========================================================
    # PAGE SUMMARY
    # ========================================================

    print()

    print(
        f"Total available : {page_total:,}"
    )

    print(
        f"Page offset     : {page_offset}"
    )

    print(
        f"Page size       : {page_limit}"
    )

    print(
        f"Next offset     : {page_next_offset}"
    )

    print(
        f"Events returned : {len(entries)}"
    )


    # ========================================================
    # ADD EVENTS
    # ========================================================

    all_entries.extend(
        entries
    )


    print(
        f"Events collected: "
        f"{len(all_entries):,}"
    )


    # ========================================================
    # PAGINATION STOP CONDITIONS
    # ========================================================

    if not entries:

        print(
            "No entries returned. "
            "Pagination complete."
        )

        break


    if page_next_offset is None:

        print(
            "nextOffset is None. "
            "Pagination complete."
        )

        break


    if len(all_entries) >= reported_total:

        print(
            "Collected events reached "
            "the reported total."
        )

        break


    if page_next_offset <= offset:

        raise RuntimeError(
            "Invalid pagination sequence.\n"
            f"Current offset: {offset}\n"
            f"Next offset: {page_next_offset}"
        )


    # --------------------------------------------------------
    # MOVE TO NEXT PAGE
    # --------------------------------------------------------

    offset = page_next_offset


# ============================================================
# PAGINATION SUMMARY
# ============================================================

print()

print("=" * 70)
print("PAGINATION COMPLETE")
print("=" * 70)

print(
    f"Pages requested        : {page_number}"
)

print(
    f"API reported total     : "
    f"{reported_total:,}"
)

print(
    f"Events collected       : "
    f"{len(all_entries):,}"
)


# ============================================================
# CHECK TOTAL
# ============================================================

if reported_total is not None:

    if len(all_entries) == reported_total:

        print(
            "PASS: Collected event count "
            "matches API total."
        )

    else:

        print(
            "WARNING: Collected event count "
            "does not match API total."
        )


# ============================================================
# EVENT ID VALIDATION
# ============================================================

print()

print("=" * 70)
print("EVENT ID VALIDATION")
print("=" * 70)

event_ids = []

missing_event_ids = 0

for event in all_entries:

    event_id = event.get(
        "id"
    )

    if event_id:

        event_ids.append(
            str(event_id)
        )

    else:

        missing_event_ids += 1


unique_event_ids = set(
    event_ids
)

duplicate_event_count = (
    len(event_ids)
    - len(unique_event_ids)
)


print(
    f"Total event records : "
    f"{len(all_entries):,}"
)

print(
    f"Event IDs found     : "
    f"{len(event_ids):,}"
)

print(
    f"Unique event IDs    : "
    f"{len(unique_event_ids):,}"
)

print(
    f"Missing event IDs   : "
    f"{missing_event_ids:,}"
)

print(
    f"Duplicate events    : "
    f"{duplicate_event_count:,}"
)


if missing_event_ids == 0:

    print(
        "PASS: All events have event IDs."
    )

if duplicate_event_count == 0:

    print(
        "PASS: No duplicate event IDs "
        "were found across pages."
    )


# ============================================================
# EVENT TYPE VALIDATION
# ============================================================

print()

print("=" * 70)
print("EVENT TYPE VALIDATION")
print("=" * 70)

event_types = set()

for event in all_entries:

    event_type = event.get(
        "type"
    )

    if event_type:

        event_types.add(
            str(event_type).upper()
        )


print(
    f"Event types returned: "
    f"{event_types}"
)


if event_types == {"PORT_VISIT"}:

    print(
        "PASS: All events are "
        "PORT_VISIT events."
    )

else:

    print(
        "WARNING: Unexpected event "
        "types detected."
    )


# ============================================================
# VESSEL VALIDATION
# ============================================================

print()

print("=" * 70)
print("VESSEL FILTER VALIDATION")
print("=" * 70)

requested_vessels = set(
    vessel_ids
)

returned_vessels = set()

missing_vessel_ids = 0


for event in all_entries:

    vessel = event.get(
        "vessel",
        {}
    )

    if isinstance(
        vessel,
        dict
    ):

        returned_vessel_id = vessel.get(
            "id"
        )

        if returned_vessel_id:

            returned_vessels.add(
                str(returned_vessel_id)
            )

        else:

            missing_vessel_ids += 1


unexpected_vessels = (
    returned_vessels
    - requested_vessels
)


print(
    f"Requested vessels  : "
    f"{len(requested_vessels)}"
)

print(
    f"Returned vessels   : "
    f"{len(returned_vessels)}"
)

print(
    f"Missing vessel IDs : "
    f"{missing_vessel_ids}"
)

print(
    f"Unexpected vessels : "
    f"{len(unexpected_vessels)}"
)


if not unexpected_vessels:

    print(
        "PASS: No unexpected vessels "
        "were returned."
    )

else:

    print(
        "WARNING: Unexpected vessels "
        "were returned."
    )

    for vessel_id in list(
        unexpected_vessels
    )[:10]:

        print(
            f"  {vessel_id}"
        )


# ============================================================
# VESSEL COVERAGE
# ============================================================

vessels_without_events = (
    requested_vessels
    - returned_vessels
)


print()

print(
    f"Vessels with events    : "
    f"{len(returned_vessels)}"
)

print(
    f"Vessels without events : "
    f"{len(vessels_without_events)}"
)


# ============================================================
# DATE VALIDATION
# ============================================================

print()

print("=" * 70)
print("DATE VALIDATION")
print("=" * 70)

event_start_dates = []

event_end_dates = []

missing_start_dates = 0

missing_end_dates = 0


for event in all_entries:

    start = event.get(
        "start"
    )

    end = event.get(
        "end"
    )


    if start:

        event_start_dates.append(
            start
        )

    else:

        missing_start_dates += 1


    if end:

        event_end_dates.append(
            end
        )

    else:

        missing_end_dates += 1


print(
    f"Start dates found : "
    f"{len(event_start_dates):,}"
)

print(
    f"End dates found   : "
    f"{len(event_end_dates):,}"
)

print(
    f"Missing start     : "
    f"{missing_start_dates:,}"
)

print(
    f"Missing end       : "
    f"{missing_end_dates:,}"
)


if event_start_dates:

    print(
        f"Earliest start    : "
        f"{min(event_start_dates)}"
    )

    print(
        f"Latest start      : "
        f"{max(event_start_dates)}"
    )


if event_end_dates:

    print(
        f"Earliest end      : "
        f"{min(event_end_dates)}"
    )

    print(
        f"Latest end        : "
        f"{max(event_end_dates)}"
    )


# ============================================================
# PORT VISIT STRUCTURE VALIDATION
# ============================================================

print()

print("=" * 70)
print("PORT VISIT STRUCTURE VALIDATION")
print("=" * 70)

port_visit_count = 0

missing_port_visit = 0

visit_ids = []

missing_visit_ids = 0

confidence_values = set()


for event in all_entries:

    port_visit = event.get(
        "port_visit"
    )


    if isinstance(
        port_visit,
        dict
    ):

        port_visit_count += 1


        visit_id = port_visit.get(
            "visitId"
        )

        if visit_id:

            visit_ids.append(
                str(visit_id)
            )

        else:

            missing_visit_ids += 1


        confidence = port_visit.get(
            "confidence"
        )

        if confidence is not None:

            confidence_values.add(
                str(confidence)

            )

    else:

        missing_port_visit += 1


unique_visit_ids = set(
    visit_ids
)

duplicate_visit_ids = (
    len(visit_ids)
    - len(unique_visit_ids)
)


print(
    f"Port visit objects : "
    f"{port_visit_count:,}"
)

print(
    f"Missing port visit : "
    f"{missing_port_visit:,}"
)

print(
    f"Visit IDs found    : "
    f"{len(visit_ids):,}"
)

print(
    f"Unique visit IDs   : "
    f"{len(unique_visit_ids):,}"
)

print(
    f"Missing visit IDs  : "
    f"{missing_visit_ids:,}"
)

print(
    f"Duplicate visit IDs: "
    f"{duplicate_visit_ids:,}"
)

print(
    f"Confidence values  : "
    f"{confidence_values}"
)


if missing_port_visit == 0:

    print(
        "PASS: All events contain "
        "port_visit data."
    )


if missing_visit_ids == 0:

    print(
        "PASS: All port visits contain "
        "visitId."
    )


# ============================================================
# SAVE COMPLETE RAW DATASET
# ============================================================

print()

print("=" * 70)
print("SAVING COMPLETE STAGE-A DATASET")
print("=" * 70)


output_data = {
    "metadata": {
        "dataset": DATASET,
        "startDate": START_DATE,
        "endDate": END_DATE,
        "requestedVessels": vessel_ids,
        "requestedVesselCount": len(vessel_ids),
        "apiTotal": reported_total,
        "pagesRetrieved": page_number,
        "eventsCollected": len(all_entries)
    },

    "entries": all_entries
}


with open(
    OUTPUT_FILE,
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        output_data,
        file,
        indent=2,
        ensure_ascii=False
    )


print(
    "Complete raw dataset saved to:"
)

print(
    OUTPUT_FILE
)


# ============================================================
# FINAL STATUS
# ============================================================

print()

print("=" * 70)
print("STAGE A FULL PAGINATION TEST COMPLETE")
print("=" * 70)


pagination_pass = (
    reported_total is not None
    and len(all_entries) == reported_total
)

event_id_pass = (
    missing_event_ids == 0
    and duplicate_event_count == 0
)

event_type_pass = (
    event_types == {"PORT_VISIT"}
)

vessel_filter_pass = (
    len(unexpected_vessels) == 0
)

port_structure_pass = (
    missing_port_visit == 0
    and missing_visit_ids == 0
)


if (
    pagination_pass
    and event_id_pass
    and event_type_pass
    and vessel_filter_pass
    and port_structure_pass
):

    print()
    print(
        "SUCCESS: Stage A pagination "
        "validation PASSED."
    )

    print()
    print(
        "The 50-vessel Port Activity "
        "collection is ready for "
        "production-scale planning."
    )

else:

    print()
    print(
        "WARNING: Stage A validation "
        "requires further investigation."
    )


print()

print(
    "Production collection has NOT "
    "been started."
)

print()

print("=" * 70)