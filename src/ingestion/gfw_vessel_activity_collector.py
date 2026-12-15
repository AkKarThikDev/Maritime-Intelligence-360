import os
import json
import time
import requests
import pandas as pd

from datetime import datetime
from dateutil.relativedelta import relativedelta
from dotenv import load_dotenv


# ============================================================
# CONFIGURATION
# ============================================================

load_dotenv("config/.env")

GFW_API_KEY = os.getenv("GFW_API_KEY")

if not GFW_API_KEY:
    raise ValueError(
        "GFW API token was not found in config/.env"
    )


URL = (
    "https://gateway.api.globalfishingwatch.org/"
    "v3/4wings/report"
)

HEADERS = {
    "Authorization": f"Bearer {GFW_API_KEY}",
    "Content-Type": "application/json"
}


# ============================================================
# PROJECT DATA SETTINGS
# ============================================================

DATASET = "public-global-presence:latest"

START_DATE = "2022-01-01"
END_DATE = "2025-12-31"

TEMPORAL_RESOLUTION = "MONTHLY"
SPATIAL_RESOLUTION = "LOW"


# ============================================================
# COLLECTION MODE
# ============================================================
#
# True:
#     Collect six representative global tiles
#     for January 2022.
#
# False:
#     Collect the complete configured geographic
#     and temporal range.
#
# IMPORTANT:
#     After the test is successful, change this to:
#
#     TEST_MODE = False
#
# ============================================================

TEST_MODE = False


# ============================================================
# ADAPTIVE TILE SETTINGS
# ============================================================
#
# Base collection:
#     20° x 20°
#
# Dense tile:
#     20° -> four 10° tiles
#
# Very dense tile:
#     10° -> four 5° tiles
#
# Minimum tile:
#     5° x 5°
#
# ============================================================

BASE_TILE_SIZE = 20

DENSE_TILE_SIZE = 10

FALLBACK_TILE_SIZE = 5

DENSITY_LIMIT = 250_000


# ============================================================
# REQUEST SETTINGS
# ============================================================

MAX_RETRIES = 3

REQUEST_DELAY = 2

REQUEST_TIMEOUT = 180


# ============================================================
# OUTPUT PATHS
# ============================================================

RAW_FOLDER = (
    "data/raw/gfw/vessel_activity"
)

OUTPUT_FOLDER = (
    "data/raw"
)

LOG_FOLDER = (
    "data/raw/gfw"
)

CHECKPOINT_FILE = os.path.join(
    LOG_FOLDER,
    "vessel_activity_checkpoint.json"
)

REQUEST_LOG_FILE = os.path.join(
    LOG_FOLDER,
    "vessel_activity_collection_log.csv"
)

FINAL_OUTPUT_FILE = os.path.join(
    OUTPUT_FOLDER,
    "gfw_vessel_activity.csv"
)

CHUNK_FOLDER = os.path.join(
    RAW_FOLDER,
    "extracted_chunks"
)


# ============================================================
# CREATE REQUIRED DIRECTORIES
# ============================================================

for folder in [
    RAW_FOLDER,
    OUTPUT_FOLDER,
    LOG_FOLDER,
    CHUNK_FOLDER
]:
    os.makedirs(
        folder,
        exist_ok=True
    )


# ============================================================
# MONTHLY DATE RANGE GENERATOR
# ============================================================

def generate_monthly_ranges(
    start_date,
    end_date
):
    """
    Generate monthly date ranges.

    Example:

        2022-01-01 -> 2022-01-31
        2022-02-01 -> 2022-02-28
        ...

    Returns:
        List of tuples:
        [
            ("2022-01-01", "2022-01-31"),
            ...
        ]
    """

    ranges = []

    current = datetime.strptime(
        start_date,
        "%Y-%m-%d"
    )

    final_date = datetime.strptime(
        end_date,
        "%Y-%m-%d"
    )

    while current <= final_date:

        next_month = (
            current
            + relativedelta(months=1)
        )

        month_end = (
            next_month
            - relativedelta(days=1)
        )

        if month_end > final_date:
            month_end = final_date

        ranges.append(
            (
                current.strftime("%Y-%m-%d"),
                month_end.strftime("%Y-%m-%d")
            )
        )

        current = next_month

    return ranges


# ============================================================
# GLOBAL TILE GRID
# ============================================================

def build_global_tiles(
    tile_size=BASE_TILE_SIZE
):
    """
    Build the geographic tile grid.

    Longitude:
        -180 -> 180

    Latitude:
        -60 -> 80

    This is the practical project coverage used by
    the current AIS collection strategy.

    It does not represent literal polar coverage
    from -90 to +90.
    """

    tiles = []

    tile_id = 1

    longitude = -180

    while longitude < 180:

        latitude = -60

        while latitude < 80:

            lon_min = longitude

            lon_max = min(
                longitude + tile_size,
                180
            )

            lat_min = latitude

            lat_max = min(
                latitude + tile_size,
                80
            )

            tile = {
                "name": (
                    f"tile_{tile_id:03d}_"
                    f"lon_{lon_min}_{lon_max}_"
                    f"lat_{lat_min}_{lat_max}"
                ),
                "lon_min": lon_min,
                "lon_max": lon_max,
                "lat_min": lat_min,
                "lat_max": lat_max
            }

            tiles.append(tile)

            tile_id += 1

            latitude += tile_size

        longitude += tile_size

    return tiles


# ============================================================
# TILE -> GEOJSON
# ============================================================

def tile_to_geojson(tile):
    """
    Convert a tile dictionary into a GeoJSON polygon.
    """

    return {
        "type": "Polygon",
        "coordinates": [[
            [
                tile["lon_min"],
                tile["lat_min"]
            ],
            [
                tile["lon_max"],
                tile["lat_min"]
            ],
            [
                tile["lon_max"],
                tile["lat_max"]
            ],
            [
                tile["lon_min"],
                tile["lat_max"]
            ],
            [
                tile["lon_min"],
                tile["lat_min"]
            ]
        ]]
    }


# ============================================================
# TILE SIZE
# ============================================================

def get_tile_size(tile):
    """
    Return longitude width of a tile.
    """

    return round(
        tile["lon_max"]
        - tile["lon_min"],
        6
    )


# ============================================================
# SPLIT TILE
# ============================================================

def split_tile(
    tile,
    child_size
):
    """
    Split a tile into four equal children.

    Examples:

        20° -> four 10° tiles

        10° -> four 5° tiles
    """

    lon_min = tile["lon_min"]
    lon_max = tile["lon_max"]

    lat_min = tile["lat_min"]
    lat_max = tile["lat_max"]

    lon_mid = (
        lon_min + lon_max
    ) / 2

    lat_mid = (
        lat_min + lat_max
    ) / 2

    boundaries = [
        (
            lon_min,
            lon_mid,
            lat_min,
            lat_mid
        ),
        (
            lon_mid,
            lon_max,
            lat_min,
            lat_mid
        ),
        (
            lon_min,
            lon_mid,
            lat_mid,
            lat_max
        ),
        (
            lon_mid,
            lon_max,
            lat_mid,
            lat_max
        )
    ]

    children = []

    for index, (
        child_lon_min,
        child_lon_max,
        child_lat_min,
        child_lat_max
    ) in enumerate(
        boundaries,
        start=1
    ):

        child = {
            "name": (
                f"{tile['name']}_"
                f"sub{child_size}deg_{index}"
            ),
            "lon_min": child_lon_min,
            "lon_max": child_lon_max,
            "lat_min": child_lat_min,
            "lat_max": child_lat_max
        }

        children.append(child)

    return children


# ============================================================
# REQUEST GFW REPORT
# ============================================================

def request_gfw_report(
    tile,
    start_date,
    end_date
):
    """
    Send one request to the GFW 4Wings report API.

    Returns:

        {
            "status": "SUCCESS",
            "data": response_json
        }

    or:

        {
            "status": "JSON_ERROR",
            "data": None
        }

    or:

        {
            "status": "FAILED",
            "data": None
        }
    """

    params = [
        (
            "format",
            "JSON"
        ),
        (
            "datasets[0]",
            DATASET
        ),
        (
            "temporal-resolution",
            TEMPORAL_RESOLUTION
        ),
        (
            "spatial-resolution",
            SPATIAL_RESOLUTION
        ),
        (
            "date-range",
            f"{start_date},{end_date}"
        )
    ]

    body = {
        "geojson": tile_to_geojson(tile)
    }

    for attempt in range(
        1,
        MAX_RETRIES + 1
    ):

        print()
        print("=" * 70)
        print("REQUESTING GFW DATA")
        print("=" * 70)

        print(
            f"Tile    : {tile['name']}"
        )

        print(
            "Bounds  : "
            f"{tile['lon_min']},"
            f"{tile['lat_min']} -> "
            f"{tile['lon_max']},"
            f"{tile['lat_max']}"
        )

        print(
            "Size    : "
            f"{get_tile_size(tile)} x "
            f"{round(tile['lat_max'] - tile['lat_min'], 6)} "
            "degrees"
        )

        print(
            f"Date    : "
            f"{start_date} -> {end_date}"
        )

        print(
            f"Attempt : "
            f"{attempt}/{MAX_RETRIES}"
        )

        try:

            response = requests.post(
                URL,
                headers=HEADERS,
                params=params,
                json=body,
                timeout=REQUEST_TIMEOUT
            )

            print(
                f"Status  : "
                f"{response.status_code}"
            )

            # ------------------------------------------------
            # SUCCESS
            # ------------------------------------------------

            if response.status_code == 200:

                try:

                    data = response.json()

                    return {
                        "status": "SUCCESS",
                        "data": data
                    }

                except json.JSONDecodeError as error:

                    print()
                    print(
                        "JSON PARSING ERROR"
                    )

                    print(error)

                    print(
                        "The response appears to be "
                        "incomplete or too large."
                    )

                    return {
                        "status": "JSON_ERROR",
                        "data": None
                    }

            # ------------------------------------------------
            # TEMPORARY ERRORS
            # ------------------------------------------------

            if response.status_code in [
                429,
                500,
                502,
                503,
                504
            ]:

                print(
                    "Temporary API/server error."
                )

                print(
                    response.text[:500]
                )

                if attempt < MAX_RETRIES:

                    wait_time = (
                        attempt * 10
                    )

                    print(
                        f"Waiting "
                        f"{wait_time} seconds..."
                    )

                    time.sleep(
                        wait_time
                    )

                continue

            # ------------------------------------------------
            # NON-RETRYABLE ERROR
            # ------------------------------------------------

            print(
                "API ERROR:"
            )

            print(
                response.text[:1000]
            )

            return {
                "status": "FAILED",
                "data": None
            }

        except requests.exceptions.Timeout:

            print(
                "Request timed out."
            )

            if attempt < MAX_RETRIES:

                wait_time = (
                    attempt * 10
                )

                print(
                    f"Waiting "
                    f"{wait_time} seconds..."
                )

                time.sleep(
                    wait_time
                )

        except requests.exceptions.RequestException as error:

            print(
                f"Request error: {error}"
            )

            if attempt < MAX_RETRIES:

                wait_time = (
                    attempt * 10
                )

                print(
                    f"Waiting "
                    f"{wait_time} seconds..."
                )

                time.sleep(
                    wait_time
                )

    print(
        "Request failed after "
        "maximum retries."
    )

    return {
        "status": "FAILED",
        "data": None
    }


# ============================================================
# EXTRACT RECORDS
# ============================================================

def extract_records(data):
    """
    Extract vessel activity records from
    the GFW report response.
    """

    if not data:
        return []

    entries = data.get(
        "entries",
        []
    )

    if not entries:
        return []

    records = []

    for entry in entries:

        dataset_records = entry.get(
            "public-global-presence:v4.0",
            []
        )

        if dataset_records:

            records.extend(
                dataset_records
            )

    return records


# ============================================================
# CHECKPOINT
# ============================================================

def create_empty_checkpoint():
    """
    Create a new checkpoint structure.
    """

    return {
        "completed": {},
        "failed": [],
        "pending": {}
    }


def load_checkpoint():
    """
    Load checkpoint from disk.

    completed:
        Requests whose data has been successfully
        saved or whose parent has been intentionally
        split into children.

    pending:
        Requests that still need processing.

    failed:
        Requests that failed after retries.
    """

    if not os.path.exists(
        CHECKPOINT_FILE
    ):

        return create_empty_checkpoint()

    try:

        with open(
            CHECKPOINT_FILE,
            "r",
            encoding="utf-8"
        ) as file:

            checkpoint = json.load(file)

        checkpoint.setdefault(
            "completed",
            {}
        )

        checkpoint.setdefault(
            "failed",
            []
        )

        checkpoint.setdefault(
            "pending",
            {}
        )

        return checkpoint

    except (
        json.JSONDecodeError,
        OSError
    ):

        print()
        print(
            "WARNING:"
        )

        print(
            "Checkpoint could not be read."
        )

        print(
            "Starting with a fresh checkpoint."
        )

        return create_empty_checkpoint()


def save_checkpoint(
    checkpoint
):
    """
    Save checkpoint atomically.

    A temporary file is written first and then
    replaced so an interruption is less likely
    to corrupt the checkpoint.
    """

    temp_file = (
        CHECKPOINT_FILE
        + ".tmp"
    )

    with open(
        temp_file,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            checkpoint,
            file,
            indent=2
        )

    os.replace(
        temp_file,
        CHECKPOINT_FILE
    )


# ============================================================
# REQUEST KEY
# ============================================================

def make_request_key(
    tile,
    start_date,
    end_date
):
    """
    Create a unique identifier for a tile/date request.
    """

    return (
        f"{tile['name']}|"
        f"{start_date}|"
        f"{end_date}"
    )


# ============================================================
# PENDING TASK MANAGEMENT
# ============================================================

def add_pending_task(
    checkpoint,
    tile,
    start_date,
    end_date
):
    """
    Add a request to the persistent pending queue.
    """

    request_key = make_request_key(
        tile,
        start_date,
        end_date
    )

    if request_key in checkpoint["completed"]:
        return request_key

    checkpoint["pending"][
        request_key
    ] = {
        "tile": tile,
        "start_date": start_date,
        "end_date": end_date
    }

    return request_key


def remove_pending_task(
    checkpoint,
    request_key
):
    """
    Remove a request from the pending queue.
    """

    checkpoint["pending"].pop(
        request_key,
        None
    )


# ============================================================
# FAILED TASK MANAGEMENT
# ============================================================

def remove_failed_task(
    checkpoint,
    request_key
):
    """
    Remove an existing failed task so that it can
    be retried cleanly.
    """

    checkpoint["failed"] = [
        item
        for item in checkpoint["failed"]
        if not (
            isinstance(item, dict)
            and item.get("request_key")
            == request_key
        )
        and item != request_key
    ]


def add_failed_task(
    checkpoint,
    tile,
    start_date,
    end_date,
    status
):
    """
    Add a failed request only once.
    """

    request_key = make_request_key(
        tile,
        start_date,
        end_date
    )

    remove_failed_task(
        checkpoint,
        request_key
    )

    checkpoint["failed"].append(
        {
            "request_key": request_key,
            "tile": tile,
            "start_date": start_date,
            "end_date": end_date,
            "status": status
        }
    )


# ============================================================
# RAW RESPONSE
# ============================================================

def save_raw_response(
    data,
    tile,
    start_date,
    end_date
):
    """
    Save the complete API response as JSON.
    """

    filename = (
        f"{tile['name']}_"
        f"{start_date}_"
        f"{end_date}.json"
    )

    filepath = os.path.join(
        RAW_FOLDER,
        filename
    )

    with open(
        filepath,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            data,
            file,
            indent=2
        )

    print(
        f"Raw saved: {filepath}"
    )

    return filepath


# ============================================================
# EXTRACTED CHUNK PATH
# ============================================================

def make_chunk_path(
    tile,
    start_date,
    end_date
):
    """
    Create the path for an extracted CSV chunk.
    """

    filename = (
        f"{tile['name']}_"
        f"{start_date}_"
        f"{end_date}.csv"
    )

    return os.path.join(
        CHUNK_FOLDER,
        filename
    )


# ============================================================
# SAVE EXTRACTED CHUNK
# ============================================================

def save_extracted_chunk(
    records,
    tile,
    start_date,
    end_date
):
    """
    Save extracted records as CSV.

    The chunk is the actual dataset used later
    to build the final vessel activity dataset.
    """

    if not records:

        return None

    filepath = make_chunk_path(
        tile,
        start_date,
        end_date
    )

    df = pd.DataFrame(
        records
    )

    df.to_csv(
        filepath,
        index=False
    )

    print(
        f"Extracted chunk saved: "
        f"{filepath}"
    )

    return filepath


# ============================================================
# COLLECTION LOG
# ============================================================

def append_collection_log(
    row
):
    """
    Append one request result to the collection log.
    """

    df = pd.DataFrame(
        [row]
    )

    write_header = not os.path.exists(
        REQUEST_LOG_FILE
    )

    df.to_csv(
        REQUEST_LOG_FILE,
        mode="a",
        header=write_header,
        index=False
    )


# ============================================================
# PROCESS ONE TILE
# ============================================================

def process_tile(
    tile,
    start_date,
    end_date,
    checkpoint,
    collection_stats
):
    """
    Process one geographic tile/date range.

    Adaptive strategy:

        20° tile
            |
            +-- normal -> save
            |
            +-- dense -> split to 10°

        10° tile
            |
            +-- normal -> save
            |
            +-- dense -> split to 5°

        5° tile
            |
            +-- save even if dense

    JSON parsing errors on large tiles are also handled
    by splitting the tile.
    """

    request_key = make_request_key(
        tile,
        start_date,
        end_date
    )

    # --------------------------------------------------------
    # ALREADY COMPLETED
    # --------------------------------------------------------

    if request_key in checkpoint["completed"]:

        remove_pending_task(
            checkpoint,
            request_key
        )

        save_checkpoint(
            checkpoint
        )

        print()
        print(
            "SKIPPING COMPLETED REQUEST"
        )

        print(
            tile["name"]
        )

        return

    # --------------------------------------------------------
    # PERSIST PENDING TASK BEFORE API CALL
    # --------------------------------------------------------

    add_pending_task(
        checkpoint,
        tile,
        start_date,
        end_date
    )

    save_checkpoint(
        checkpoint
    )

    tile_size = get_tile_size(
        tile
    )

    # --------------------------------------------------------
    # REQUEST API
    # --------------------------------------------------------

    result = request_gfw_report(
        tile,
        start_date,
        end_date
    )

    status = result["status"]

    # ========================================================
    # JSON ERROR
    # ========================================================

    if status == "JSON_ERROR":

        # ----------------------------------------------------
        # SPLIT IF POSSIBLE
        # ----------------------------------------------------

        if tile_size > FALLBACK_TILE_SIZE:

            if tile_size > DENSE_TILE_SIZE:

                child_size = (
                    DENSE_TILE_SIZE
                )

            else:

                child_size = (
                    FALLBACK_TILE_SIZE
                )

            print()
            print(
                f"JSON error on "
                f"{tile_size}° tile."
            )

            print(
                f"Splitting into "
                f"{child_size}° children."
            )

            children = split_tile(
                tile,
                child_size
            )

            child_keys = []

            for child in children:

                child_key = add_pending_task(
                    checkpoint,
                    child,
                    start_date,
                    end_date
                )

                child_keys.append(
                    child_key
                )

            # Mark parent as resolved by splitting.
            checkpoint["completed"][
                request_key
            ] = {
                "status": "SPLIT_JSON_ERROR",
                "records": 0,
                "children": child_keys
            }

            remove_pending_task(
                checkpoint,
                request_key
            )

            save_checkpoint(
                checkpoint
            )

            append_collection_log(
                {
                    "request_key": request_key,
                    "tile": tile["name"],
                    "start_date": start_date,
                    "end_date": end_date,
                    "tile_size": tile_size,
                    "status": "SPLIT_JSON_ERROR",
                    "records": 0
                }
            )

            # Process children immediately.
            for child in children:

                process_tile(
                    child,
                    start_date,
                    end_date,
                    checkpoint,
                    collection_stats
                )

            return

        # ----------------------------------------------------
        # 5° TILE JSON ERROR
        # ----------------------------------------------------

        print()
        print(
            "JSON error at minimum "
            "5° tile."
        )

        add_failed_task(
            checkpoint,
            tile,
            start_date,
            end_date,
            "FAILED_JSON_AT_5DEG"
        )

        remove_pending_task(
            checkpoint,
            request_key
        )

        save_checkpoint(
            checkpoint
        )

        append_collection_log(
            {
                "request_key": request_key,
                "tile": tile["name"],
                "start_date": start_date,
                "end_date": end_date,
                "tile_size": tile_size,
                "status": "FAILED_JSON_AT_5DEG",
                "records": 0
            }
        )

        return

    # ========================================================
    # API FAILURE
    # ========================================================

    if status == "FAILED":

        print()
        print(
            "REQUEST FAILED"
        )

        add_failed_task(
            checkpoint,
            tile,
            start_date,
            end_date,
            "FAILED"
        )

        remove_pending_task(
            checkpoint,
            request_key
        )

        save_checkpoint(
            checkpoint
        )

        append_collection_log(
            {
                "request_key": request_key,
                "tile": tile["name"],
                "start_date": start_date,
                "end_date": end_date,
                "tile_size": tile_size,
                "status": "FAILED",
                "records": 0
            }
        )

        return

    # ========================================================
    # SUCCESS
    # ========================================================

    data = result["data"]

    records = extract_records(
        data
    )

    record_count = len(
        records
    )

    print()
    print(
        f"Records returned: "
        f"{record_count:,}"
    )

    # ========================================================
    # DENSE TILE
    # ========================================================

    if (
        record_count > DENSITY_LIMIT
        and tile_size > FALLBACK_TILE_SIZE
    ):

        if tile_size > DENSE_TILE_SIZE:

            child_size = (
                DENSE_TILE_SIZE
            )

        else:

            child_size = (
                FALLBACK_TILE_SIZE
            )

        print()
        print(
            "DENSE TILE DETECTED"
        )

        print(
            f"Records : "
            f"{record_count:,}"
        )

        print(
            f"Current : "
            f"{tile_size}°"
        )

        print(
            f"Split   : "
            f"{child_size}°"
        )

        children = split_tile(
            tile,
            child_size
        )

        child_keys = []

        # ----------------------------------------------------
        # Persist ALL children before processing them.
        #
        # This is the critical checkpoint/resume fix.
        # ----------------------------------------------------

        for child in children:

            child_key = add_pending_task(
                checkpoint,
                child,
                start_date,
                end_date
            )

            child_keys.append(
                child_key
            )

        # ----------------------------------------------------
        # Parent is marked as SPLIT_DENSE.
        #
        # Parent data is deliberately NOT saved as final data.
        # Only the child data is retained.
        # ----------------------------------------------------

        checkpoint["completed"][
            request_key
        ] = {
            "status": "SPLIT_DENSE",
            "records": record_count,
            "children": child_keys
        }

        remove_pending_task(
            checkpoint,
            request_key
        )

        save_checkpoint(
            checkpoint
        )

        append_collection_log(
            {
                "request_key": request_key,
                "tile": tile["name"],
                "start_date": start_date,
                "end_date": end_date,
                "tile_size": tile_size,
                "status": "SPLIT_DENSE",
                "records": record_count
            }
        )

        # ----------------------------------------------------
        # Process children.
        #
        # If the program stops during this loop, the remaining
        # children are already stored in checkpoint["pending"].
        # ----------------------------------------------------

        for child in children:

            process_tile(
                child,
                start_date,
                end_date,
                checkpoint,
                collection_stats
            )

        return

    # ========================================================
    # RETAIN TILE
    # ========================================================

    raw_path = save_raw_response(
        data,
        tile,
        start_date,
        end_date
    )

    chunk_path = save_extracted_chunk(
        records,
        tile,
        start_date,
        end_date
    )

    # --------------------------------------------------------
    # Mark request completed.
    # --------------------------------------------------------

    checkpoint["completed"][
        request_key
    ] = {
        "status": "SUCCESS",
        "records": record_count,
        "raw_file": raw_path,
        "chunk_file": chunk_path,
        "tile_size": tile_size
    }

    remove_pending_task(
        checkpoint,
        request_key
    )

    remove_failed_task(
        checkpoint,
        request_key
    )

    save_checkpoint(
        checkpoint
    )

    append_collection_log(
        {
            "request_key": request_key,
            "tile": tile["name"],
            "start_date": start_date,
            "end_date": end_date,
            "tile_size": tile_size,
            "status": "SUCCESS",
            "records": record_count
        }
    )

    collection_stats[
        "successful_requests"
    ] += 1

    collection_stats[
        "records"
    ] += record_count

    time.sleep(
        REQUEST_DELAY
    )


# ============================================================
# CLEAN DATAFRAME
# ============================================================

def clean_dataframe(
    df
):
    """
    Standardize the extracted vessel activity dataset.

    IMPORTANT:

    The GFW 'hours' field is preserved as supplied
    by GFW.

    It is NOT replaced with:

        exit_timestamp - entry_timestamp
    """

    # --------------------------------------------------------
    # Normalize column names
    # --------------------------------------------------------

    df.columns = [
        str(column).strip()
        for column in df.columns
    ]

    # --------------------------------------------------------
    # Rename columns
    # --------------------------------------------------------

    rename_map = {
    "entryTimestamp": "entry_timestamp",
    "exitTimestamp": "exit_timestamp",

    "firstTransmissionDate":
        "first_transmission_date",

    "lastTransmissionDate":
        "last_transmission_date",

    "shipName": "vessel_name",

    "vesselId": "vessel_id",

    "vesselType": "vessel_type",

    "gearType": "gear_type",
    "geartype": "gear_type",

    "lat": "latitude",
    "lon": "longitude"
}

    df = df.rename(
        columns=rename_map
    )

    # --------------------------------------------------------
    # Timestamp columns
    # --------------------------------------------------------

    timestamp_columns = [
        "date",
        "entry_timestamp",
        "exit_timestamp",
        "first_transmission_date",
        "last_transmission_date"
    ]

    for column in timestamp_columns:

        if column in df.columns:

            df[column] = pd.to_datetime(
                df[column],
                errors="coerce",
                utc=True
            )

    # --------------------------------------------------------
    # Numeric columns
    # --------------------------------------------------------

    numeric_columns = [
        "latitude",
        "longitude",
        "hours",
        "imo",
        "mmsi"
    ]

    for column in numeric_columns:

        if column in df.columns:

            df[column] = pd.to_numeric(
                df[column],
                errors="coerce"
            )

    # --------------------------------------------------------
    # Remove exact duplicates
    # --------------------------------------------------------

    before = len(df)

    df = df.drop_duplicates(
        keep="first"
    )

    duplicates_removed = (
        before - len(df)
    )

    print(
        f"Exact duplicates removed: "
        f"{duplicates_removed:,}"
    )

    # --------------------------------------------------------
    # Sort
    # --------------------------------------------------------

    sort_columns = []

    if "date" in df.columns:

        sort_columns.append(
            "date"
        )

    if "vessel_id" in df.columns:

        sort_columns.append(
            "vessel_id"
        )

    if sort_columns:

        df = df.sort_values(
            sort_columns
        )

    return df


# ============================================================
# BUILD FINAL DATASET
# ============================================================

def build_final_dataset():
    """
    Read all extracted CSV chunks and build the final
    vessel activity CSV.

    This function should only be called after all requests
    have completed successfully.
    """

    print()
    print("=" * 70)
    print(
        "BUILDING FINAL VESSEL ACTIVITY DATASET"
    )
    print("=" * 70)

    chunk_files = [
        os.path.join(
            CHUNK_FOLDER,
            filename
        )
        for filename in os.listdir(
            CHUNK_FOLDER
        )
        if filename.lower().endswith(
            ".csv"
        )
    ]

    chunk_files.sort()

    print(
        f"Extracted chunks found: "
        f"{len(chunk_files):,}"
    )

    if not chunk_files:

        print(
            "No extracted chunks found."
        )

        return

    frames = []

    for index, filepath in enumerate(
        chunk_files,
        start=1
    ):

        print(
            f"Reading chunk "
            f"{index}/{len(chunk_files)}: "
            f"{os.path.basename(filepath)}"
        )

        try:

            chunk = pd.read_csv(
                filepath
            )

            frames.append(
                chunk
            )

        except Exception as error:

            print(
                f"Could not read chunk: "
                f"{filepath}"
            )

            print(
                f"Error: {error}"
            )

            raise

    if not frames:

        print(
            "No usable records found."
        )

        return

    df = pd.concat(
        frames,
        ignore_index=True
    )

    del frames

    print()
    print(
        f"Records before final cleaning: "
        f"{len(df):,}"
    )

    # --------------------------------------------------------
    # Cleaning
    # --------------------------------------------------------

    df = clean_dataframe(
        df
    )

    # --------------------------------------------------------
    # Final exact deduplication
    # --------------------------------------------------------

    before = len(df)

    df = df.drop_duplicates(
        keep="first"
    )

    duplicates_removed = (
        before - len(df)
    )

    print(
        f"Final exact duplicates removed: "
        f"{duplicates_removed:,}"
    )

    # --------------------------------------------------------
    # Sort
    # --------------------------------------------------------

    sort_columns = []

    if "date" in df.columns:

        sort_columns.append(
            "date"
        )

    if "vessel_id" in df.columns:

        sort_columns.append(
            "vessel_id"
        )

    if sort_columns:

        df = df.sort_values(
            sort_columns
        )

    # --------------------------------------------------------
    # Save
    # --------------------------------------------------------

    df.to_csv(
        FINAL_OUTPUT_FILE,
        index=False
    )

    print()
    print("=" * 70)
    print(
        "FINAL DATASET SAVED"
    )
    print("=" * 70)

    print(
        f"File          : "
        f"{FINAL_OUTPUT_FILE}"
    )

    print(
        f"Final records : "
        f"{len(df):,}"
    )

    if "vessel_id" in df.columns:

        print(
            f"Unique vessels: "
            f"{df['vessel_id'].nunique():,}"
        )

    if "date" in df.columns:

        print(
            f"Date range    : "
            f"{df['date'].min()} "
            f"-> "
            f"{df['date'].max()}"
        )

    if "vessel_type" in df.columns:

        print(
            f"Vessel types  : "
            f"{df['vessel_type'].nunique():,}"
        )

    if "flag" in df.columns:

        print(
            f"Flags         : "
            f"{df['flag'].nunique():,}"
        )

    if "gear_type" in df.columns:

        print(
            f"Gear types    : "
            f"{df['gear_type'].nunique():,}"
        )

    print()
    print(
        "Columns:"
    )

    for column in df.columns:

        print(
            f"  - {column}"
        )


# ============================================================
# MAIN
# ============================================================

def main():

    print()
    print("=" * 70)
    print(
        "GFW VESSEL ACTIVITY COLLECTOR"
    )
    print("=" * 70)

    print(
        f"Dataset          : "
        f"{DATASET}"
    )

    print(
        f"Period           : "
        f"{START_DATE} -> {END_DATE}"
    )

    print(
        f"Resolution       : "
        f"{TEMPORAL_RESOLUTION}"
    )

    print(
        f"Base tile        : "
        f"{BASE_TILE_SIZE}° x "
        f"{BASE_TILE_SIZE}°"
    )

    print(
        f"Dense tile       : "
        f"{DENSE_TILE_SIZE}° x "
        f"{DENSE_TILE_SIZE}°"
    )

    print(
        f"Fallback tile    : "
        f"{FALLBACK_TILE_SIZE}° x "
        f"{FALLBACK_TILE_SIZE}°"
    )

    print(
        f"Density limit    : "
        f"{DENSITY_LIMIT:,}"
    )

    print(
        f"Test mode        : "
        f"{TEST_MODE}"
    )

    # ========================================================
    # BUILD GLOBAL GRID
    # ========================================================

    base_tiles = build_global_tiles(
        BASE_TILE_SIZE
    )

    print()
    print(
        "GLOBAL TILE GRID"
    )

    print(
        f"Base tiles       : "
        f"{len(base_tiles):,}"
    )

    print(
        "Longitude range  : "
        "-180 to 180"
    )

    print(
        "Latitude range   : "
        "-60 to 80"
    )

    # ========================================================
    # GENERATE DATE CHUNKS
    # ========================================================

    date_chunks = generate_monthly_ranges(
        START_DATE,
        END_DATE
    )

    print(
        f"Date chunks      : "
        f"{len(date_chunks):,}"
    )

    # ========================================================
    # TEST MODE
    # ========================================================

    if TEST_MODE:

        print()
        print(
            "TEST MODE ENABLED"
        )

        print(
            "Testing six representative "
            "global tiles for January 2022."
        )

        selected_bounds = {
            (
                -140,
                -120,
                -60,
                -40
            ),
            (
                100,
                120,
                -40,
                -20
            ),
            (
                -80,
                -60,
                -20,
                0
            ),
            (
                0,
                20,
                0,
                20
            ),
            (
                40,
                60,
                20,
                40
            ),
            (
                -20,
                0,
                40,
                60
            )
        }

        selected_tiles = [
            tile
            for tile in base_tiles
            if (
                tile["lon_min"],
                tile["lon_max"],
                tile["lat_min"],
                tile["lat_max"]
            ) in selected_bounds
        ]

        date_chunks = [
            (
                "2022-01-01",
                "2022-01-31"
            )
        ]

        print()
        print(
            "Selected test tiles:"
        )

        for tile in selected_tiles:

            print(
                f"- {tile['name']}"
            )

    else:

        selected_tiles = base_tiles

        print()
        print(
            "FULL COLLECTION MODE ENABLED"
        )

    # ========================================================
    # REQUEST COUNT
    # ========================================================

    total_base_requests = (
        len(selected_tiles)
        * len(date_chunks)
    )

    print()
    print(
        f"Initial base requests: "
        f"{total_base_requests:,}"
    )

    # ========================================================
    # LOAD CHECKPOINT
    # ========================================================

    checkpoint = load_checkpoint()

    print()
    print(
        f"Checkpoint completed: "
        f"{len(checkpoint['completed']):,}"
    )

    print(
        f"Checkpoint pending  : "
        f"{len(checkpoint['pending']):,}"
    )

    print(
        f"Checkpoint failed   : "
        f"{len(checkpoint['failed']):,}"
    )

    # ========================================================
    # RUN STATISTICS
    # ========================================================

    collection_stats = {
        "successful_requests": 0,
        "records": 0
    }

    # ========================================================
    # RETRY PREVIOUSLY FAILED REQUESTS
    # ========================================================

    failed_snapshot = [
        item
        for item in checkpoint["failed"]
        if isinstance(
            item,
            dict
        )
    ]

    if failed_snapshot:

        print()
        print("=" * 70)
        print(
            "RETRYING PREVIOUSLY FAILED REQUESTS"
        )
        print("=" * 70)

        print(
            f"Failed requests: "
            f"{len(failed_snapshot):,}"
        )

        for task in failed_snapshot:

            request_key = task[
                "request_key"
            ]

            remove_failed_task(
                checkpoint,
                request_key
            )

            save_checkpoint(
                checkpoint
            )

            process_tile(
                task["tile"],
                task["start_date"],
                task["end_date"],
                checkpoint,
                collection_stats
            )

    # ========================================================
    # RESUME PENDING REQUESTS
    # ========================================================

    pending_snapshot = list(
        checkpoint[
            "pending"
        ].values()
    )

    if pending_snapshot:

        print()
        print("=" * 70)
        print(
            "RESUMING PENDING REQUESTS"
        )
        print("=" * 70)

        print(
            f"Pending requests: "
            f"{len(pending_snapshot):,}"
        )

        for task in pending_snapshot:

            process_tile(
                task["tile"],
                task["start_date"],
                task["end_date"],
                checkpoint,
                collection_stats
            )

    # ========================================================
    # BASE COLLECTION
    # ========================================================

    request_counter = 0

    for tile in selected_tiles:

        for (
            start_date,
            end_date
        ) in date_chunks:

            request_counter += 1

            print()
            print("=" * 70)

            print(
                f"BASE REQUEST "
                f"{request_counter}/"
                f"{total_base_requests}"
            )

            print("=" * 70)

            process_tile(
                tile,
                start_date,
                end_date,
                checkpoint,
                collection_stats
            )

    # ========================================================
    # FINAL COLLECTION STATUS
    # ========================================================

    print()
    print("=" * 70)
    print(
        "COLLECTION SUMMARY"
    )
    print("=" * 70)

    print(
        f"Successful requests this run: "
        f"{collection_stats['successful_requests']:,}"
    )

    print(
        f"Records collected this run: "
        f"{collection_stats['records']:,}"
    )

    print(
        f"Checkpoint completed total: "
        f"{len(checkpoint['completed']):,}"
    )

    print(
        f"Checkpoint pending total: "
        f"{len(checkpoint['pending']):,}"
    )

    print(
        f"Checkpoint failed total: "
        f"{len(checkpoint['failed']):,}"
    )

    print()
    print(
        f"Checkpoint: "
        f"{CHECKPOINT_FILE}"
    )

    print(
        f"Request log: "
        f"{REQUEST_LOG_FILE}"
    )

    # ========================================================
    # FINAL DATASET BUILD
    # ========================================================

    if checkpoint["pending"]:

        print()
        print("=" * 70)
        print(
            "COLLECTION INCOMPLETE"
        )
        print("=" * 70)

        print(
            "Pending requests remain."
        )

        print(
            "The final dataset will NOT be rebuilt."
        )

        print(
            "Run the collector again to resume."
        )

    elif checkpoint["failed"]:

        print()
        print("=" * 70)
        print(
            "COLLECTION INCOMPLETE"
        )
        print("=" * 70)

        print(
            "Failed requests remain."
        )

        print(
            "The final dataset will NOT be rebuilt."
        )

        print(
            "Run the collector again to retry them."
        )

    else:

        build_final_dataset()

    # ========================================================
    # FINISHED
    # ========================================================

    print()
    print("=" * 70)
    print(
        "COLLECTION PROCESS FINISHED"
    )
    print("=" * 70)


# ============================================================
# SCRIPT ENTRY POINT
# ============================================================

if __name__ == "__main__":
    main()