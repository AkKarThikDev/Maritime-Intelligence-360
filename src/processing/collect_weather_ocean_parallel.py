import subprocess
import time
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr


# ============================================================
# CONFIGURATION
# ============================================================

MANIFEST = Path(
    "data/raw/weather_ocean/production/batch_manifest.csv"
)

BATCH_DIR = Path(
    "data/raw/weather_ocean/production/location_batches"
)

RESULT_DIR = Path(
    "data/raw/weather_ocean/production/batch_results"
)

DATASET = "cmems_mod_glo_phy_anfc_merged-uv_PT1H-i_202211"

START_DATE = "2022-01-01"
END_DATE = "2026-01-01"

DEPTH = "0.49402499198913574"

MAX_RETRIES = 3

RETRY_DELAYS = [20, 60, 120]

SUBPROCESS_TIMEOUT = 1800


RESULT_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# ============================================================
# AFFECTED LOCATIONS
# ============================================================

AFFECTED_LOCATIONS = {
    157440,
    241303,
    422775,
    429272,
    431300,
    453309,
}


# ============================================================
# LOAD MANIFEST
# ============================================================

manifest = pd.read_csv(MANIFEST)

print("=" * 70)
print("WEATHER/OCEAN VALID-GRID CORRECTION")
print("=" * 70)

print(
    f"Total batches in manifest: {len(manifest):,}"
)


# ============================================================
# FIND BATCHES CONTAINING AFFECTED LOCATIONS
# ============================================================

affected_batches = []


for _, row in manifest.iterrows():

    # IMPORTANT:
    # Manifest contains values such as:
    # batch_0001
    # batch_0002
    # etc.

    batch_id = str(
        row["BatchID"]
    ).strip()

    batch_file = (
        BATCH_DIR /
        f"{batch_id}.csv"
    )

    if not batch_file.exists():

        print(
            f"WARNING: Missing batch file: "
            f"{batch_file}"
        )

        continue

    locations = pd.read_csv(
        batch_file
    )

    location_keys = set(
        locations["LocationKey"]
        .astype(int)
    )

    found = (
        location_keys
        &
        AFFECTED_LOCATIONS
    )

    if found:

        affected_batches.append(
            {
                "BatchID": batch_id,
                "Locations": sorted(found)
            }
        )


# ============================================================
# DISPLAY AFFECTED BATCHES
# ============================================================

print()
print(
    "Affected batches:"
)

print("-" * 70)


for item in affected_batches:

    print(
        f"{item['BatchID']} "
        f"-> LocationKeys "
        f"{item['Locations']}"
    )


print()

print(
    f"Affected batch count: "
    f"{len(affected_batches)}"
)


if not affected_batches:

    print()
    print(
        "ERROR: No affected batches were found."
    )

    raise SystemExit(1)


# ============================================================
# PROCESS ONE AFFECTED BATCH
# ============================================================

def process_batch(
    batch_id,
    affected_location_keys
):

    batch_file = (
        BATCH_DIR /
        f"{batch_id}.csv"
    )

    output_file = (
        RESULT_DIR /
        f"{batch_id}.csv"
    )

    temp_nc = (
        Path(
            "data/raw/weather_ocean/production"
        )
        /
        f"corrected_{batch_id}.nc"
    )


    # ========================================================
    # LOAD LOCATION INFORMATION
    # ========================================================

    locations_df = pd.read_csv(
        batch_file
    )

    # Keep only affected locations
    locations_df = locations_df[
        locations_df["LocationKey"]
        .astype(int)
        .isin(affected_location_keys)
    ].copy()


    print()
    print("=" * 70)
    print(
        f"PROCESSING {batch_id}"
    )
    print("=" * 70)

    print(
        f"Locations to correct: "
        f"{len(locations_df)}"
    )

    print(
        f"LocationKeys: "
        f"{locations_df['LocationKey'].astype(int).tolist()}"
    )


    # ========================================================
    # BOUNDING BOX
    # ========================================================

    lat_min = (
        locations_df["Latitude"].min()
        - 0.5
    )

    lat_max = (
        locations_df["Latitude"].max()
        + 0.5
    )

    lon_min = (
        locations_df["Longitude"].min()
        - 0.5
    )

    lon_max = (
        locations_df["Longitude"].max()
        + 0.5
    )


    print(
        f"Bounding box:"
    )

    print(
        f"Latitude : "
        f"{lat_min:.4f} "
        f"to "
        f"{lat_max:.4f}"
    )

    print(
        f"Longitude: "
        f"{lon_min:.4f} "
        f"to "
        f"{lon_max:.4f}"
    )


    # ========================================================
    # COPERNICUS COMMAND
    # ========================================================

    command = [

        "copernicusmarine",

        "subset",

        "--dataset-id",
        DATASET,

        "--variable",
        "uo",

        "--variable",
        "vo",

        "--start-datetime",
        START_DATE,

        "--end-datetime",
        END_DATE,

        "--minimum-longitude",
        str(lon_min),

        "--maximum-longitude",
        str(lon_max),

        "--minimum-latitude",
        str(lat_min),

        "--maximum-latitude",
        str(lat_max),

        "--minimum-depth",
        DEPTH,

        "--maximum-depth",
        DEPTH,

        "--force-download",

        "--output-directory",
        str(temp_nc.parent),

        "--output-filename",
        temp_nc.name,
    ]


    # ========================================================
    # DOWNLOAD WITH RETRIES
    # ========================================================

    download_success = False


    for attempt in range(
        1,
        MAX_RETRIES + 1
    ):

        try:

            print()
            print(
                f"Download attempt "
                f"{attempt}/{MAX_RETRIES}"
            )

            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=SUBPROCESS_TIMEOUT
            )


            if result.returncode != 0:

                raise RuntimeError(
                    result.stderr[-3000:]
                )


            if not temp_nc.exists():

                raise RuntimeError(
                    "Copernicus output file "
                    "was not created."
                )


            download_success = True

            break


        except Exception as e:

            print(
                f"Attempt {attempt} failed:"
            )

            print(e)


            if attempt < MAX_RETRIES:

                delay = RETRY_DELAYS[
                    min(
                        attempt - 1,
                        len(RETRY_DELAYS) - 1
                    )
                ]

                print(
                    f"Waiting {delay} seconds..."
                )

                time.sleep(
                    delay
                )


    if not download_success:

        raise RuntimeError(
            f"Failed to download "
            f"{batch_id} after "
            f"{MAX_RETRIES} attempts."
        )


    # ========================================================
    # OPEN NETCDF
    # ========================================================

    print()
    print(
        "Opening Copernicus NetCDF..."
    )


    ds = xr.open_dataset(
        temp_nc
    )


    print(
        f"Dimensions: {dict(ds.sizes)}"
    )


    # ========================================================
    # EXTRACT VARIABLES
    # ========================================================

    uo = ds["uo"].squeeze()

    vo = ds["vo"].squeeze()


    # ========================================================
    # CURRENT SPEED
    # ========================================================

    current_speed = np.sqrt(
        uo ** 2 +
        vo ** 2
    )


    # ========================================================
    # CONVERT TO DATAFRAME
    # ========================================================

    print(
        "Converting current data..."
    )


    weather_df = xr.Dataset(
        {
            "CurrentSpeed":
                current_speed,

            "EastwardCurrent":
                uo,

            "NorthwardCurrent":
                vo,
        }
    ).to_dataframe().reset_index()


    # ========================================================
    # DATE KEY
    # ========================================================

    weather_df["DateKey"] = (
        pd.to_datetime(
            weather_df["time"]
        )
        .dt.strftime("%Y%m%d")
        .astype(int)
    )


    # ========================================================
    # PRODUCTION DATE FILTER
    # ========================================================

    weather_df = weather_df[
        (
            weather_df["DateKey"]
            >= 20220101
        )
        &
        (
            weather_df["DateKey"]
            <= 20251231
        )
    ].copy()


    # ========================================================
    # DAILY AGGREGATION
    # ========================================================

    print(
        "Calculating daily statistics..."
    )


    daily = (

        weather_df

        .groupby(
            [
                "DateKey",
                "latitude",
                "longitude"
            ],
            dropna=False
        )

        .agg(

            CurrentSpeedMean=(
                "CurrentSpeed",
                "mean"
            ),

            CurrentSpeedMax=(
                "CurrentSpeed",
                "max"
            ),

            EastwardCurrentMean=(
                "EastwardCurrent",
                "mean"
            ),

            NorthwardCurrentMean=(
                "NorthwardCurrent",
                "mean"
            ),

            EastwardCurrentMax=(
                "EastwardCurrent",
                "max"
            ),

            NorthwardCurrentMax=(
                "NorthwardCurrent",
                "max"
            ),
        )

        .reset_index()
    )


    # ========================================================
    # FIND VALID GRID POINTS
    # ========================================================

    print()
    print(
        "Finding nearest VALID ocean grid points..."
    )


    # Count valid daily observations
    # for every Copernicus grid point

    coverage = (

        daily

        .groupby(
            [
                "latitude",
                "longitude"
            ]
        )

        ["CurrentSpeedMean"]

        .apply(
            lambda x:
            x.notna().sum()
        )

        .reset_index(
            name="ValidDays"
        )
    )


    output_rows = []


    # ========================================================
    # PROCESS EACH LOCATION
    # ========================================================

    for _, location in locations_df.iterrows():

        location_key = int(
            location["LocationKey"]
        )

        target_lat = float(
            location["Latitude"]
        )

        target_lon = float(
            location["Longitude"]
        )


        # ----------------------------------------------------
        # Prefer grid points with complete 1461-day coverage
        # ----------------------------------------------------

        valid_candidates = coverage[
            coverage["ValidDays"]
            == 1461
        ].copy()


        # ----------------------------------------------------
        # If no complete grid point exists,
        # use the highest available coverage
        # ----------------------------------------------------

        if valid_candidates.empty:

            maximum_coverage = (
                coverage["ValidDays"]
                .max()
            )

            valid_candidates = (
                coverage[
                    coverage["ValidDays"]
                    == maximum_coverage
                ]
                .copy()
            )


        # ----------------------------------------------------
        # Calculate geographic distance
        # ----------------------------------------------------

        valid_candidates["Distance"] = np.sqrt(

            (
                valid_candidates["latitude"]
                - target_lat
            ) ** 2

            +

            (
                valid_candidates["longitude"]
                - target_lon
            ) ** 2
        )


        # ----------------------------------------------------
        # Select nearest valid grid point
        # ----------------------------------------------------

        best = (
            valid_candidates
            .sort_values("Distance")
            .iloc[0]
        )


        matched_lat = float(
            best["latitude"]
        )

        matched_lon = float(
            best["longitude"]
        )

        valid_days = int(
            best["ValidDays"]
        )

        distance = float(
            best["Distance"]
        )


        # ----------------------------------------------------
        # Extract selected grid point
        # ----------------------------------------------------

        matched = daily[
            np.isclose(
                daily["latitude"],
                matched_lat
            )
            &
            np.isclose(
                daily["longitude"],
                matched_lon
            )
        ].copy()


        # ----------------------------------------------------
        # Add LocationKey
        # ----------------------------------------------------

        matched["LocationKey"] = (
            location_key
        )


        # ----------------------------------------------------
        # Keep required columns
        # ----------------------------------------------------

        matched = matched[
            [
                "LocationKey",
                "DateKey",
                "CurrentSpeedMean",
                "CurrentSpeedMax",
                "EastwardCurrentMean",
                "NorthwardCurrentMean",
                "EastwardCurrentMax",
                "NorthwardCurrentMax",
            ]
        ]


        output_rows.append(
            matched
        )


        print(
            f"Location {location_key}: "
            f"({target_lat}, {target_lon}) "
            f"-> "
            f"({matched_lat:.4f}, "
            f"{matched_lon:.4f}) "
            f"| Distance={distance:.4f}° "
            f"| ValidDays={valid_days}"
        )


    # ========================================================
    # COMBINE CORRECTED LOCATIONS
    # ========================================================

    final_batch = pd.concat(
        output_rows,
        ignore_index=True
    )


    final_batch = (
        final_batch
        .sort_values(
            [
                "LocationKey",
                "DateKey"
            ]
        )
        .reset_index(drop=True)
    )


    # ========================================================
    # VALIDATE
    # ========================================================

    duplicate_count = (
        final_batch
        .duplicated(
            [
                "LocationKey",
                "DateKey"
            ]
        )
        .sum()
    )


    measurement_columns = [

        "CurrentSpeedMean",

        "CurrentSpeedMax",

        "EastwardCurrentMean",

        "NorthwardCurrentMean",

        "EastwardCurrentMax",

        "NorthwardCurrentMax",
    ]


    missing_count = (
        final_batch[
            measurement_columns
        ]
        .isna()
        .sum()
        .sum()
    )


    print()
    print(
        f"Corrected rows: "
        f"{len(final_batch):,}"
    )

    print(
        f"Duplicate Location-Date: "
        f"{duplicate_count}"
    )

    print(
        f"Missing measurement cells: "
        f"{missing_count:,}"
    )


    if duplicate_count != 0:

        raise ValueError(
            "Duplicate Location-Date "
            "pairs detected."
        )


    if missing_count != 0:

        raise ValueError(
            "Missing Weather/Ocean "
            "measurements remain."
        )


    # ========================================================
    # SAVE CORRECTED BATCH
    # ========================================================

    final_batch.to_csv(
        output_file,
        index=False
    )


    print()
    print(
        f"Saved corrected batch:"
    )

    print(
        output_file
    )


    # ========================================================
    # CLEANUP
    # ========================================================

    ds.close()


    try:

        temp_nc.unlink()

    except Exception:

        pass


    print(
        f"SUCCESS: {batch_id}"
    )

    return batch_id


# ============================================================
# RUN CORRECTION
# ============================================================

start_time = time.time()

successful_batches = []

failed_batches = {}


print()
print("=" * 70)
print(
    "STARTING AFFECTED-BATCH CORRECTION"
)
print("=" * 70)


for item in affected_batches:

    batch_id = item["BatchID"]

    try:

        result = process_batch(
            batch_id,
            item["Locations"]
        )

        successful_batches.append(
            result
        )

    except Exception as e:

        failed_batches[
            batch_id
        ] = str(e)

        print()
        print(
            f"FAILED: {batch_id}"
        )

        print(e)


# ============================================================
# FINAL SUMMARY
# ============================================================

elapsed = (
    time.time() - start_time
) / 60


print()
print("=" * 70)
print(
    "CORRECTION COMPLETE"
)
print("=" * 70)


print(
    f"Successful batches: "
    f"{len(successful_batches)}"
)


print(
    f"Failed batches: "
    f"{len(failed_batches)}"
)


print(
    f"Elapsed time: "
    f"{elapsed:.2f} minutes"
)


if failed_batches:

    print()
    print(
        "FAILED BATCHES:"
    )

    for batch_id, error in (
        failed_batches.items()
    ):

        print(
            f"{batch_id}: "
            f"{error}"
        )

    raise SystemExit(1)


print()
print(
    "ALL AFFECTED BATCHES "
    "CORRECTED SUCCESSFULLY."
)