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

load_dotenv("config/.env")

GFW_API_KEY = os.getenv("GFW_API_KEY")

if not GFW_API_KEY:
    raise SystemExit("ERROR: GFW_API_KEY not found in config/.env")


URL = "https://gateway.api.globalfishingwatch.org/v3/4wings/report"

DATASET = "public-global-fishing-effort:latest"

START_YEAR = 2022
END_YEAR = 2025

OUTPUT_DIR = Path(
    "data/raw/gfw/fishing_effort"
)

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)

CHECKPOINT_FILE = OUTPUT_DIR / "checkpoint.json"

FINAL_RAW_FILE = OUTPUT_DIR / "fishing_effort_all_years.json"

FINAL_CSV_FILE = OUTPUT_DIR / "fishing_effort_all_years.csv"


# ============================================================
# API CONFIGURATION
# ============================================================

HEADERS = {
    "Authorization": f"Bearer {GFW_API_KEY}",
    "Content-Type": "application/json"
}


# ============================================================
# REQUEST SETTINGS
# ============================================================

MAX_RETRIES = 3

REQUEST_TIMEOUT = 120

RETRY_WAIT_SECONDS = 30


# ============================================================
# CHECKPOINT FUNCTIONS
# ============================================================

def load_checkpoint():

    if not CHECKPOINT_FILE.exists():

        return {
            "completed_years": [],
            "failed_years": []
        }

    try:

        with open(
            CHECKPOINT_FILE,
            "r",
            encoding="utf-8"
        ) as file:

            return json.load(file)

    except Exception:

        print(
            "WARNING: Checkpoint could not be read."
        )

        return {
            "completed_years": [],
            "failed_years": []
        }


def save_checkpoint(checkpoint):

    temp_file = CHECKPOINT_FILE.with_suffix(".tmp")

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

    temp_file.replace(CHECKPOINT_FILE)


# ============================================================
# REQUEST PARAMETERS
# ============================================================

def build_params(start_date, end_date):

    return [
        ("format", "JSON"),
        (
            "datasets[0]",
            DATASET
        ),
        (
            "temporal-resolution",
            "MONTHLY"
        ),
        (
            "spatial-resolution",
            "LOW"
        ),
        (
            "spatial-aggregation",
            "true"
        ),
        (
            "group-by",
            "FLAGANDGEARTYPE"
        ),
        (
            "date-range",
            f"{start_date},{end_date}"
        )
    ]


# ============================================================
# GLOBAL POLYGON
# ============================================================

GLOBAL_GEOJSON = {

    "type": "Polygon",

    "coordinates": [[

        [-179.9, -80],

        [179.9, -80],

        [179.9, 89.9],

        [-179.9, 89.9],

        [-179.9, -80]

    ]]
}


BODY = {
    "geojson": GLOBAL_GEOJSON
}


# ============================================================
# EXTRACT RECORDS FROM GFW RESPONSE
# ============================================================

def extract_records(data):

    entries = data.get(
        "entries",
        []
    )

    if not entries:

        return []

    # Current GFW response structure:
    #
    # entries
    #   └── public-global-fishing-effort:v4.0
    #           └── records

    if (

        len(entries) == 1

        and isinstance(
            entries[0],
            dict
        )

        and len(entries[0]) == 1

    ):

        dataset_key = next(
            iter(entries[0])
        )

        records = entries[0][
            dataset_key
        ]

    else:

        records = entries

    if not isinstance(
        records,
        list
    ):

        raise ValueError(
            "Unexpected GFW response structure."
        )

    return records


# ============================================================
# REQUEST ONE YEAR
# ============================================================

def collect_year(year):

    start_date = f"{year}-01-01"

    end_date = f"{year + 1}-01-01"

    params = build_params(
        start_date,
        end_date
    )

    print()
    print("=" * 70)
    print(
        f"COLLECTING YEAR {year}"
    )
    print("=" * 70)

    print(
        f"Date range : "
        f"{start_date} → {end_date}"
    )

    print(
        "Temporal   : MONTHLY"
    )

    print(
        "Group      : FLAGANDGEARTYPE"
    )

    print(
        "Spatial    : GLOBAL / AGGREGATED"
    )

    print()

    for attempt in range(
        1,
        MAX_RETRIES + 1
    ):

        print(
            f"Attempt {attempt}/{MAX_RETRIES}"
        )

        try:

            response = requests.post(

                URL,

                headers=HEADERS,

                params=params,

                json=BODY,

                timeout=REQUEST_TIMEOUT

            )

        except requests.exceptions.Timeout:

            print(
                "Request timed out."
            )

            if attempt < MAX_RETRIES:

                print(
                    f"Waiting "
                    f"{RETRY_WAIT_SECONDS} "
                    f"seconds..."
                )

                time.sleep(
                    RETRY_WAIT_SECONDS
                )

                continue

            return None

        except requests.exceptions.RequestException as e:

            print(
                f"Request error: {e}"
            )

            if attempt < MAX_RETRIES:

                time.sleep(
                    RETRY_WAIT_SECONDS
                )

                continue

            return None


        print(
            "HTTP Status:",
            response.status_code
        )


        # ----------------------------------------------------
        # SUCCESS
        # ----------------------------------------------------

        if response.status_code in (
            200,
            201
        ):

            try:

                data = response.json()

            except Exception:

                print(
                    "ERROR: Response is not valid JSON."
                )

                print(
                    response.text[:3000]
                )

                return None


            records = extract_records(
                data
            )


            print(
                "Records returned:",
                f"{len(records):,}"
            )


            if not records:

                print(
                    "WARNING: "
                    "No records returned."
                )

                return None


            # ------------------------------------------------
            # VALIDATE REQUIRED FIELDS
            # ------------------------------------------------

            required = {
                "date",
                "flag",
                "geartype",
                "hours"
            }

            returned_columns = set()

            for record in records:

                if isinstance(
                    record,
                    dict
                ):

                    returned_columns.update(
                        record.keys()
                    )


            missing = (
                required
                - returned_columns
            )


            if missing:

                print(
                    "ERROR: Missing fields:",
                    missing
                )

                return None


            # ------------------------------------------------
            # SAVE RAW YEAR
            # ------------------------------------------------

            raw_file = (
                OUTPUT_DIR
                / f"fishing_effort_{year}.json"
            )


            with open(
                raw_file,
                "w",
                encoding="utf-8"
            ) as file:

                json.dump(
                    records,
                    file,
                    indent=2
                )


            print(
                f"Raw file saved: "
                f"{raw_file}"
            )


            # ------------------------------------------------
            # CREATE DATAFRAME
            # ------------------------------------------------

            df = pd.DataFrame(
                records
            )


            # ------------------------------------------------
            # STANDARDIZE COLUMNS
            # ------------------------------------------------

            df["date"] = pd.to_datetime(
                df["date"],
                errors="coerce"
            )


            df["hours"] = pd.to_numeric(
                df["hours"],
                errors="coerce"
            )


            df["vesselIDs"] = pd.to_numeric(
                df.get(
                    "vesselIDs"
                ),
                errors="coerce"
            )


            df["flag"] = (

                df["flag"]
                .fillna("UNKNOWN")
                .replace(
                    "",
                    "UNKNOWN"
                )
                .astype(str)
                .str.upper()

            )


            df["geartype"] = (

                df["geartype"]
                .fillna("UNKNOWN")
                .replace(
                    "",
                    "UNKNOWN"
                )
                .astype(str)
                .str.lower()

            )


            # ------------------------------------------------
            # DATE VALIDATION
            # ------------------------------------------------

            df = df[
                (df["date"] >= start_date)
                &
                (df["date"] < end_date)
            ].copy()


            # ------------------------------------------------
            # REMOVE INVALID VALUES
            # ------------------------------------------------

            df = df.dropna(
                subset=[
                    "date",
                    "hours"
                ]
            ).copy()


            df = df[
                df["hours"] >= 0
            ].copy()


            # ------------------------------------------------
            # DATE KEY
            # ------------------------------------------------

            df["DateKey"] = (

                df["date"]
                .dt.strftime(
                    "%Y%m01"
                )
                .astype(int)

            )


            # ------------------------------------------------
            # FINAL YEAR DATA
            # ------------------------------------------------

            year_df = df[

                [
                    "DateKey",
                    "flag",
                    "geartype",
                    "hours",
                    "vesselIDs"
                ]

            ].copy()


            year_df = year_df.rename(

                columns={

                    "flag":
                        "FlagCode",

                    "geartype":
                        "GearType",

                    "hours":
                        "FishingHours",

                    "vesselIDs":
                        "FishingVessels"

                }

            )


            # ------------------------------------------------
            # COMBINE DUPLICATE KEYS
            # ------------------------------------------------

            year_df = (

                year_df

                .groupby(

                    [
                        "DateKey",
                        "FlagCode",
                        "GearType"
                    ],

                    as_index=False

                )

                .agg(

                    FishingHours=(
                        "FishingHours",
                        "sum"
                    ),

                    FishingVessels=(
                        "FishingVessels",
                        "sum"
                    )

                )

            )


            # ------------------------------------------------
            # SAVE PROCESSED YEAR
            # ------------------------------------------------

            processed_file = (

                OUTPUT_DIR
                / f"fishing_effort_{year}.csv"

            )


            year_df.to_csv(
                processed_file,
                index=False
            )


            # ------------------------------------------------
            # YEAR SUMMARY
            # ------------------------------------------------

            print()
            print(
                f"Year {year} validation:"
            )

            print(
                "Rows:",
                f"{len(year_df):,}"
            )

            print(
                "Months:",
                year_df[
                    "DateKey"
                ].nunique()
            )

            print(
                "Flags:",
                year_df[
                    "FlagCode"
                ].nunique()
            )

            print(
                "Gear types:",
                year_df[
                    "GearType"
                ].nunique()
            )

            print(
                "Fishing hours:",
                f"{year_df['FishingHours'].sum():,.2f}"
            )

            print(
                "Fishing vessels:",
                f"{year_df['FishingVessels'].sum():,.0f}"
            )

            print(
                f"Processed file saved: "
                f"{processed_file}"
            )


            return year_df


        # ----------------------------------------------------
        # RATE LIMIT
        # ----------------------------------------------------

        elif response.status_code == 429:

            print(
                "GFW returned HTTP 429."
            )

            if attempt < MAX_RETRIES:

                wait_time = (
                    RETRY_WAIT_SECONDS
                    * attempt
                )

                print(
                    f"Waiting "
                    f"{wait_time} seconds..."
                )

                time.sleep(
                    wait_time
                )

                continue

            return None


        # ----------------------------------------------------
        # SERVER / GATEWAY ERRORS
        # ----------------------------------------------------

        elif response.status_code in (
            500,
            502,
            503,
            504,
            524
        ):

            print(
                "Temporary/server error:"
            )

            print(
                response.text[:2000]
            )

            if attempt < MAX_RETRIES:

                wait_time = (
                    RETRY_WAIT_SECONDS
                    * attempt
                )

                print(
                    f"Waiting "
                    f"{wait_time} seconds..."
                )

                time.sleep(
                    wait_time
                )

                continue

            return None


        # ----------------------------------------------------
        # OTHER API ERROR
        # ----------------------------------------------------

        else:

            print(
                "GFW API ERROR:"
            )

            print(
                response.text[:5000]
            )

            return None


    return None


# ============================================================
# MAIN PRODUCTION COLLECTION
# ============================================================

def main():

    print()
    print("=" * 70)
    print("GFW FISHING EFFORT PRODUCTION COLLECTION")
    print("=" * 70)

    print(
        f"Years: {START_YEAR} → {END_YEAR}"
    )

    print(
        "Dataset:",
        DATASET
    )

    print(
        "Temporal resolution: MONTHLY"
    )

    print(
        "Grouping: FLAGANDGEARTYPE"
    )

    print(
        "Spatial aggregation: TRUE"
    )

    print()


    checkpoint = load_checkpoint()

    completed_years = set(
        checkpoint.get(
            "completed_years",
            []
        )
    )


    all_years = {}

    # ========================================================
    # COLLECT EACH YEAR SEQUENTIALLY
    # ========================================================

    for year in range(
        START_YEAR,
        END_YEAR + 1
    ):

        processed_file = (

            OUTPUT_DIR
            / f"fishing_effort_{year}.csv"

        )


        # ----------------------------------------------------
        # RESUME EXISTING YEAR
        # ----------------------------------------------------

        if (

            year in completed_years

            and processed_file.exists()

        ):

            print()
            print(
                f"Year {year} already completed."
            )

            print(
                "Loading checkpoint file..."
            )

            year_df = pd.read_csv(
                processed_file
            )

            all_years[year] = year_df

            continue


        # ----------------------------------------------------
        # COLLECT YEAR
        # ----------------------------------------------------

        year_df = collect_year(
            year
        )


        if year_df is None:

            print()
            print("=" * 70)
            print(
                f"YEAR {year} FAILED"
            )
            print("=" * 70)

            if year not in checkpoint[
                "failed_years"
            ]:

                checkpoint[
                    "failed_years"
                ].append(year)


            save_checkpoint(
                checkpoint
            )


            raise SystemExit(
                f"Production stopped at "
                f"year {year}."
            )


        all_years[year] = year_df


        # ----------------------------------------------------
        # CHECKPOINT SUCCESS
        # ----------------------------------------------------

        if year not in completed_years:

            checkpoint[
                "completed_years"
            ].append(year)


        if year in checkpoint[
            "failed_years"
        ]:

            checkpoint[
                "failed_years"
            ].remove(year)


        save_checkpoint(
            checkpoint
        )


        print()
        print(
            f"CHECKPOINT SAVED: "
            f"{year} COMPLETE"
        )


        # ----------------------------------------------------
        # IMPORTANT:
        # 4Wings permits one active report.
        # Wait briefly before next report.
        # ----------------------------------------------------

        if year < END_YEAR:

            print()
            print(
                "Waiting 10 seconds "
                "before next GFW report..."
            )

            time.sleep(10)


    # ========================================================
    # COMBINE ALL YEARS
    # ========================================================

    print()
    print("=" * 70)
    print("COMBINING ALL YEARS")
    print("=" * 70)


    combined_df = pd.concat(
        all_years.values(),
        ignore_index=True
    )


    # ========================================================
    # FINAL DUPLICATE CHECK
    # ========================================================

    key_columns = [

        "DateKey",
        "FlagCode",
        "GearType"

    ]


    duplicates = combined_df.duplicated(
        subset=key_columns
    ).sum()


    print(
        "Duplicate fact keys:",
        duplicates
    )


    if duplicates > 0:

        print(
            "Aggregating duplicate "
            "Date + Flag + Gear rows..."
        )


        combined_df = (

            combined_df

            .groupby(
                key_columns,
                as_index=False
            )

            .agg(

                FishingHours=(
                    "FishingHours",
                    "sum"
                ),

                FishingVessels=(
                    "FishingVessels",
                    "sum"
                )

            )

        )


    # ========================================================
    # FINAL SORT
    # ========================================================

    combined_df = combined_df.sort_values(

        key_columns

    ).reset_index(
        drop=True
    )


    # ========================================================
    # FINAL VALIDATION
    # ========================================================

    print()
    print("=" * 70)
    print("FINAL FACT FISHING EFFORT VALIDATION")
    print("=" * 70)


    print(
        "Rows:",
        f"{len(combined_df):,}"
    )


    print(
        "Unique DateKey:",
        combined_df[
            "DateKey"
        ].nunique()
    )


    print(
        "Unique Flags:",
        combined_df[
            "FlagCode"
        ].nunique()
    )


    print(
        "Unique Gear Types:",
        combined_df[
            "GearType"
        ].nunique()
    )


    print(
        "Date range:",
        combined_df[
            "DateKey"
        ].min(),
        "→",
        combined_df[
            "DateKey"
        ].max()
    )


    print(
        "Total Fishing Hours:",
        f"{combined_df['FishingHours'].sum():,.2f}"
    )


    print(
        "Total Fishing Vessels:",
        f"{combined_df['FishingVessels'].sum():,.0f}"
    )


    print(
        "NULL FishingHours:",
        combined_df[
            "FishingHours"
        ].isna().sum()
    )


    print(
        "Negative FishingHours:",
        (
            combined_df[
                "FishingHours"
            ] < 0
            ).sum()
    )


    print(
        "NULL FishingVessels:",
        combined_df[
            "FishingVessels"
        ].isna().sum()
    )


    print(
        "Duplicate final keys:",
        combined_df.duplicated(
            subset=key_columns
        ).sum()
    )


    # ========================================================
    # EXPECTED MONTH CHECK
    # ========================================================

    expected_months = pd.date_range(

        start="2022-01-01",

        end="2025-12-01",

        freq="MS"

    )


    actual_months = pd.to_datetime(

        combined_df[
            "DateKey"
        ].astype(str),

        format="%Y%m%d",

        errors="coerce"

    ).dt.to_period(
        "M"
    ).unique()


    expected_periods = (
        expected_months
        .to_period("M")
    )


    missing_months = (

        expected_periods
        .difference(actual_months)

    )


    print()
    print(
        "Expected months:",
        len(expected_periods)
    )

    print(
        "Actual months:",
        len(actual_months)
    )

    print(
        "Missing months:",
        len(missing_months)
    )


    if len(missing_months) > 0:

        print(
            "Missing:",
            list(missing_months)
        )

        raise SystemExit(
            "ERROR: Missing months detected."
        )


    # ========================================================
    # SAVE FINAL CSV
    # ========================================================

    combined_df.to_csv(

        FINAL_CSV_FILE,

        index=False

    )


    # ========================================================
    # SAVE FINAL RAW JSON
    # ========================================================

    all_raw_records = []

    for year in range(
        START_YEAR,
        END_YEAR + 1
    ):

        raw_file = (

            OUTPUT_DIR
            / f"fishing_effort_{year}.json"

        )

        if raw_file.exists():

            with open(
                raw_file,
                "r",
                encoding="utf-8"
            ) as file:

                records = json.load(
                    file
                )

                all_raw_records.extend(
                    records
                )


    with open(
        FINAL_RAW_FILE,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            all_raw_records,
            file,
            indent=2
        )


    # ========================================================
    # FINAL OUTPUT
    # ========================================================

    print()
    print("=" * 70)
    print("FISHING EFFORT COLLECTION COMPLETE")
    print("=" * 70)

    print()
    print(
        f"Final CSV: {FINAL_CSV_FILE}"
    )

    print(
        f"Final rows: "
        f"{len(combined_df):,}"
    )

    print()
    print(
        "CHECKPOINT:"
    )

    print(
        checkpoint
    )

    print()
    print(
        "PASS — FACT FISHING EFFORT RAW DATA READY"
    )


# ============================================================
# RUN
# ============================================================

if __name__ == "__main__":

    main()