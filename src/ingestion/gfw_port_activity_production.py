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

ENV_PATH = PROJECT_ROOT / "config" / ".env"
VESSEL_FILE = PROJECT_ROOT / "data" / "processed" / "dimensions" / "dim_vessel.csv"

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "gfw"
    / "port_activity"
    / "production"
)

CHECKPOINT_FILE = OUTPUT_DIR / "checkpoint.json"
SUMMARY_FILE = OUTPUT_DIR / "collection_summary.json"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================
# GFW API CONFIGURATION
# ============================================================

load_dotenv(ENV_PATH)

GFW_API_TOKEN = os.getenv("GFW_API_TOKEN")

if not GFW_API_TOKEN:
    raise RuntimeError(
        "GFW_API_TOKEN not found.\n"
        f"Check your .env file:\n{ENV_PATH}"
    )

API_URL = "https://gateway.api.globalfishingwatch.org/v3/events"

DATASET = "public-global-port-visits-events:latest"

START_DATE = "2022-01-01T00:00:00Z"
END_DATE = "2026-01-01T00:00:00Z"


# ============================================================
# PRODUCTION PARAMETERS
# ============================================================

TOTAL_VESSELS = None

VESSELS_PER_REQUEST = 50

PAGE_SIZE = 100

MAX_RETRIES = 5

RETRY_BASE_SECONDS = 5

REQUEST_TIMEOUT = 180

SLEEP_BETWEEN_PAGES = 0.2

SLEEP_BETWEEN_BATCHES = 1.0


# ============================================================
# HTTP SESSION
# ============================================================

session = requests.Session()

session.headers.update(
    {
        "Authorization": f"Bearer {GFW_API_TOKEN}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
)


# ============================================================
# LOAD VESSELS
# ============================================================

print("=" * 80)
print("GFW PORT ACTIVITY - FULL PRODUCTION COLLECTION")
print("=" * 80)

print(f"\nProject root : {PROJECT_ROOT}")
print(f"Vessel file  : {VESSEL_FILE}")
print(f"Output dir   : {OUTPUT_DIR}")

if not VESSEL_FILE.exists():
    raise FileNotFoundError(
        f"Vessel dimension file not found:\n{VESSEL_FILE}"
    )

vessels_df = pd.read_csv(VESSEL_FILE)

if "vesselId" not in vessels_df.columns:
    raise ValueError(
        "Column 'vesselId' was not found in dim_vessel.csv"
    )

vessel_ids = (
    vessels_df["vesselId"]
    .dropna()
    .astype(str)
    .drop_duplicates()
    .tolist()
)

if TOTAL_VESSELS is not None:
    vessel_ids = vessel_ids[:TOTAL_VESSELS]

TOTAL_VESSELS_ACTUAL = len(vessel_ids)

print(f"\nVessels loaded : {TOTAL_VESSELS_ACTUAL:,}")

# Create batches
batches = [
    vessel_ids[i : i + VESSELS_PER_REQUEST]
    for i in range(
        0,
        TOTAL_VESSELS_ACTUAL,
        VESSELS_PER_REQUEST,
    )
]

TOTAL_BATCHES = len(batches)

print(f"Vessels/batch  : {VESSELS_PER_REQUEST}")
print(f"Total batches  : {TOTAL_BATCHES:,}")


# ============================================================
# CHECKPOINT FUNCTIONS
# ============================================================

def load_checkpoint():

    if not CHECKPOINT_FILE.exists():

        return {
            "completed_batches": [],
            "total_events": 0,
            "total_pages": 0,
            "failed_batches": [],
            "started_at": time.strftime(
                "%Y-%m-%d %H:%M:%S"
            ),
        }

    with open(CHECKPOINT_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_checkpoint(checkpoint):

    temp_file = CHECKPOINT_FILE.with_suffix(".tmp")

    with open(temp_file, "w", encoding="utf-8") as f:

        json.dump(
            checkpoint,
            f,
            indent=4,
        )

    temp_file.replace(CHECKPOINT_FILE)


checkpoint = load_checkpoint()

completed_batches = set(
    checkpoint.get("completed_batches", [])
)

print(
    f"\nPreviously completed batches : "
    f"{len(completed_batches):,}"
)

print(
    f"Previously collected events   : "
    f"{checkpoint.get('total_events', 0):,}"
)


# ============================================================
# API REQUEST
# ============================================================

def request_page(vessel_batch, offset):

    payload = {
        "datasets": [DATASET],
        "startDate": START_DATE,
        "endDate": END_DATE,
        "vessels": vessel_batch,
    }

    params = {
        "offset": offset,
        "limit": PAGE_SIZE,
    }

    for attempt in range(1, MAX_RETRIES + 1):

        try:

            response = session.post(
                API_URL,
                params=params,
                json=payload,
                timeout=REQUEST_TIMEOUT,
            )

            if response.status_code in (200, 201):

                return response.json()

            print(
                f"      API status {response.status_code} "
                f"(attempt {attempt}/{MAX_RETRIES})"
            )

            try:
                error_text = response.text[:1000]
                print(f"      Response: {error_text}")
            except Exception:
                pass

        except requests.RequestException as e:

            print(
                f"      Request error: {e} "
                f"(attempt {attempt}/{MAX_RETRIES})"
            )

        if attempt < MAX_RETRIES:

            wait_time = RETRY_BASE_SECONDS * attempt

            print(
                f"      Retrying in {wait_time}s..."
            )

            time.sleep(wait_time)

    raise RuntimeError(
        f"API request failed after "
        f"{MAX_RETRIES} attempts. "
        f"Offset={offset}"
    )


# ============================================================
# VALIDATE PAGE
# ============================================================

def validate_page(data, requested_vessels):

    events = data.get("entries", [])

    event_ids = []

    returned_vessels = set()

    for event in events:

        event_id = event.get("id")

        if event_id:
            event_ids.append(event_id)

        vessel = event.get("vessel", {})

        vessel_id = vessel.get("id")

        if vessel_id:
            returned_vessels.add(str(vessel_id))

    # Duplicate IDs within page
    if len(event_ids) != len(set(event_ids)):

        raise ValueError(
            "Duplicate event IDs detected within API page."
        )

    # Unexpected vessels
    unexpected = returned_vessels - set(
        requested_vessels
    )

    if unexpected:

        raise ValueError(
            f"Unexpected vessel IDs detected: "
            f"{list(unexpected)[:10]}"
        )

    return {
        "events": len(events),
        "unique_event_ids": len(set(event_ids)),
        "returned_vessels": len(returned_vessels),
        "unexpected_vessels": len(unexpected),
    }


# ============================================================
# SAVE BATCH
# ============================================================

def save_batch(batch_number, events):

    output_file = (
        OUTPUT_DIR
        / f"batch_{batch_number:05d}.json"
    )

    temp_file = output_file.with_suffix(".tmp")

    output = {
        "batch_number": batch_number,
        "event_count": len(events),
        "events": events,
    }

    with open(temp_file, "w", encoding="utf-8") as f:

        json.dump(
            output,
            f,
            ensure_ascii=False,
        )

    temp_file.replace(output_file)

    return output_file


# ============================================================
# PROCESS BATCH
# ============================================================

def process_batch(batch_number, vessel_batch):

    print("\n" + "-" * 80)

    print(
        f"BATCH {batch_number:,}/{TOTAL_BATCHES:,}"
    )

    print(
        f"Vessels in batch : {len(vessel_batch):,}"
    )

    print(
        f"First vessel     : {vessel_batch[0]}"
    )

    print(
        f"Last vessel      : {vessel_batch[-1]}"
    )

    start_time = time.time()

    offset = 0

    batch_events = []

    page_number = 0

    expected_total = None

    seen_event_ids = set()

    while True:

        page_number += 1

        data = request_page(
            vessel_batch,
            offset,
        )

        entries = data.get(
            "entries",
            [],
        )

        if expected_total is None:

            expected_total = data.get(
                "total",
                0,
            )

            print(
                f"API total events : "
                f"{expected_total:,}"
            )

        validation = validate_page(
            data,
            vessel_batch,
        )

        for event in entries:

            event_id = event.get("id")

            if event_id:

                if event_id in seen_event_ids:

                    raise ValueError(
                        f"Duplicate event ID across pages: "
                        f"{event_id}"
                    )

                seen_event_ids.add(event_id)

            batch_events.append(event)

        print(
            f"  Page {page_number:>4} | "
            f"Offset {offset:>7} | "
            f"Received {len(entries):>4} | "
            f"Batch total {len(batch_events):>7} | "
            f"Vessels {validation['returned_vessels']:>2}/"
            f"{len(vessel_batch)}"
        )

        next_offset = data.get("nextOffset")

        # ----------------------------------------------------
        # END CONDITIONS
        # ----------------------------------------------------

        if not entries:
            break

        if (
            expected_total is not None
            and len(batch_events) >= expected_total
        ):
            break

        if next_offset is None:
            break

        if next_offset <= offset:
            raise RuntimeError(
                f"Pagination did not advance. "
                f"offset={offset}, "
                f"nextOffset={next_offset}"
            )

        offset = next_offset

        time.sleep(SLEEP_BETWEEN_PAGES)

    # --------------------------------------------------------
    # FINAL BATCH VALIDATION
    # --------------------------------------------------------

    if expected_total is not None:

        if len(batch_events) != expected_total:

            raise RuntimeError(
                f"Batch {batch_number} incomplete. "
                f"Expected {expected_total:,}, "
                f"received {len(batch_events):,}."
            )

    elapsed = time.time() - start_time

    output_file = save_batch(
        batch_number,
        batch_events,
    )

    print(
        f"\n  ✓ Batch completed"
    )

    print(
        f"  Events      : {len(batch_events):,}"
    )

    print(
        f"  Pages       : {page_number:,}"
    )

    print(
        f"  Unique IDs  : {len(seen_event_ids):,}"
    )

    print(
        f"  Time        : {elapsed / 60:.2f} min"
    )

    print(
        f"  Saved       : {output_file}"
    )

    return {
        "batch_number": batch_number,
        "vessel_count": len(vessel_batch),
        "event_count": len(batch_events),
        "page_count": page_number,
        "elapsed_seconds": elapsed,
        "output_file": str(output_file),
    }


# ============================================================
# MAIN COLLECTION
# ============================================================

production_start = time.time()

successful_batches = []

try:

    for batch_index, vessel_batch in enumerate(
        batches,
        start=1,
    ):

        # ----------------------------------------------------
        # SKIP COMPLETED BATCHES
        # ----------------------------------------------------

        if batch_index in completed_batches:

            print(
                f"\n[SKIP] Batch "
                f"{batch_index:,}/{TOTAL_BATCHES:,} "
                f"already completed."
            )

            continue

        try:

            result = process_batch(
                batch_index,
                vessel_batch,
            )

            successful_batches.append(result)

            # ------------------------------------------------
            # CHECKPOINT
            # ------------------------------------------------

            completed_batches.add(
                batch_index
            )

            checkpoint[
                "completed_batches"
            ] = sorted(
                completed_batches
            )

            checkpoint[
                "total_events"
            ] = checkpoint.get(
                "total_events",
                0,
            ) + result["event_count"]

            checkpoint[
                "total_pages"
            ] = checkpoint.get(
                "total_pages",
                0,
            ) + result["page_count"]

            save_checkpoint(
                checkpoint
            )

            completed_count = len(
                completed_batches
            )

            elapsed_total = (
                time.time()
                - production_start
            )

            avg_batch_time = (
                elapsed_total
                / completed_count
            )

            remaining_batches = (
                TOTAL_BATCHES
                - completed_count
            )

            estimated_remaining = (
                avg_batch_time
                * remaining_batches
            )

            print(
                "\n  CHECKPOINT SAVED"
            )

            print(
                f"  Completed : "
                f"{completed_count:,}/"
                f"{TOTAL_BATCHES:,}"
            )

            print(
                f"  Events    : "
                f"{checkpoint['total_events']:,}"
            )

            print(
                f"  Remaining : "
                f"{remaining_batches:,} batches"
            )

            print(
                f"  ETA       : "
                f"{estimated_remaining / 3600:.2f} hours"
            )

            time.sleep(
                SLEEP_BETWEEN_BATCHES
            )

        except KeyboardInterrupt:

            print(
                "\n\nCollection interrupted by user."
            )

            print(
                "Checkpoint has been preserved."
            )

            print(
                "Run the same script again "
                "to resume."
            )

            raise

        except Exception as e:

            print(
                f"\n  ✗ BATCH {batch_index} FAILED"
            )

            print(
                f"  Error: {e}"
            )

            failed_batches = checkpoint.get(
                "failed_batches",
                [],
            )

            failed_batches.append(
                {
                    "batch_number": batch_index,
                    "error": str(e),
                    "time": time.strftime(
                        "%Y-%m-%d %H:%M:%S"
                    ),
                }
            )

            checkpoint[
                "failed_batches"
            ] = failed_batches

            save_checkpoint(
                checkpoint
            )

            print(
                "  Batch recorded as failed."
            )

            print(
                "  Continuing with next batch..."
            )

            continue


except KeyboardInterrupt:

    print(
        "\nProduction collection stopped safely."
    )


# ============================================================
# FINAL SUMMARY
# ============================================================

total_elapsed = (
    time.time()
    - production_start
)

checkpoint[
    "last_run_completed_at"
] = time.strftime(
    "%Y-%m-%d %H:%M:%S"
)

save_checkpoint(
    checkpoint
)

summary = {
    "total_vessels": TOTAL_VESSELS_ACTUAL,
    "vessels_per_request": VESSELS_PER_REQUEST,
    "total_batches": TOTAL_BATCHES,
    "completed_batches": len(
        completed_batches
    ),
    "remaining_batches": (
        TOTAL_BATCHES
        - len(completed_batches)
    ),
    "total_events_collected": checkpoint.get(
        "total_events",
        0,
    ),
    "total_pages": checkpoint.get(
        "total_pages",
        0,
    ),
    "failed_batches": checkpoint.get(
        "failed_batches",
        [],
    ),
    "elapsed_seconds_this_run": total_elapsed,
    "dataset": DATASET,
    "start_date": START_DATE,
    "end_date": END_DATE,
    "output_directory": str(
        OUTPUT_DIR
    ),
}

with open(
    SUMMARY_FILE,
    "w",
    encoding="utf-8",
) as f:

    json.dump(
        summary,
        f,
        indent=4,
    )

print("\n" + "=" * 80)
print("PRODUCTION COLLECTION SUMMARY")
print("=" * 80)

print(
    f"Total vessels       : "
    f"{TOTAL_VESSELS_ACTUAL:,}"
)

print(
    f"Total batches       : "
    f"{TOTAL_BATCHES:,}"
)

print(
    f"Completed batches   : "
    f"{len(completed_batches):,}"
)

print(
    f"Remaining batches   : "
    f"{TOTAL_BATCHES - len(completed_batches):,}"
)

print(
    f"Total events        : "
    f"{checkpoint.get('total_events', 0):,}"
)

print(
    f"Total API pages     : "
    f"{checkpoint.get('total_pages', 0):,}"
)

print(
    f"Failed batches      : "
    f"{len(checkpoint.get('failed_batches', [])):,}"
)

print(
    f"Summary file        : "
    f"{SUMMARY_FILE}"
)

print("=" * 80)