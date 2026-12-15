import os
import subprocess
import pandas as pd
import numpy as np
import xarray as xr

# ============================================================
# CONFIGURATION
# ============================================================

DATASET = (
    "cmems_mod_glo_phy_anfc_merged-uv_PT1H-i_202211"
)

START_DATE = "2022-01-01"
END_DATE = "2026-01-01"

# Exact Copernicus surface depth from metadata
DEPTH = 0.49402499198913574

DIM_LOCATION = (
    r"data/processed/dimensions/dim_location.csv"
)

OUTPUT_DIR = (
    r"data/raw/weather_ocean/production/corrections"
)

MISSING_LOCATION_KEYS = [
    155274,
    427691,
    431805,
    452300,
]

# Search radius around each requested location.
# This allows us to find a nearby valid ocean grid cell
# when the nearest grid cell is land/masked.
SEARCH_RADIUS = 0.5

EXPECTED_DAYS = 1461


# ============================================================
# CREATE OUTPUT DIRECTORY
# ============================================================

os.makedirs(
    OUTPUT_DIR,
    exist_ok=True
)


# ============================================================
# LOAD DIM LOCATION
# ============================================================

locations = pd.read_csv(
    DIM_LOCATION
)

locations = locations[
    locations["LocationKey"].isin(
        MISSING_LOCATION_KEYS
    )
].copy()


# ============================================================
# VALIDATE LOCATION LIST
# ============================================================

found_ids = set(
    locations["LocationKey"].astype(int)
)

expected_ids = set(
    MISSING_LOCATION_KEYS
)

missing_from_dimension = (
    expected_ids - found_ids
)

if missing_from_dimension:

    raise ValueError(
        "These LocationKeys were not found "
        f"in DimLocation: "
        f"{sorted(missing_from_dimension)}"
    )


# ============================================================
# HEADER
# ============================================================

print("=" * 70)
print("REPAIRING MISSING WEATHER/OCEAN LOCATIONS")
print("=" * 70)

print(
    f"Locations to repair : "
    f"{len(locations)}"
)

print(
    f"Expected rows       : "
    f"{len(locations) * EXPECTED_DAYS:,}"
)

print(
    f"Date range          : "
    f"{START_DATE} -> {END_DATE}"
)

print()

print(
    locations[
        [
            "LocationKey",
            "Latitude",
            "Longitude"
        ]
    ].to_string(index=False)
)


# ============================================================
# PROCESS EACH LOCATION
# ============================================================

successful = []
failed = []


for _, row in locations.iterrows():

    location_key = int(
        row["LocationKey"]
    )

    target_lat = float(
        row["Latitude"]
    )

    target_lon = float(
        row["Longitude"]
    )

    print()
    print("=" * 70)
    print(
        f"LocationKey : {location_key}"
    )
    print(
        f"Target      : "
        f"{target_lat}, {target_lon}"
    )
    print("=" * 70)

    # --------------------------------------------------------
    # OUTPUT PATHS
    # --------------------------------------------------------

    nc_file = os.path.join(
        OUTPUT_DIR,
        f"location_{location_key}.nc"
    )

    csv_file = os.path.join(
        OUTPUT_DIR,
        f"weather_ocean_{location_key}.csv"
    )

    # Remove old files from previous failed attempts
    if os.path.exists(nc_file):
        os.remove(nc_file)

    if os.path.exists(csv_file):
        os.remove(csv_file)

    # --------------------------------------------------------
    # COPERNICUS BOUNDING BOX
    # --------------------------------------------------------

    min_lat = target_lat - SEARCH_RADIUS
    max_lat = target_lat + SEARCH_RADIUS

    min_lon = target_lon - SEARCH_RADIUS
    max_lon = target_lon + SEARCH_RADIUS

    print()
    print("Copernicus search area:")

    print(
        f"Latitude  : "
        f"{min_lat} -> {max_lat}"
    )

    print(
        f"Longitude : "
        f"{min_lon} -> {max_lon}"
    )

    # --------------------------------------------------------
    # COPERNICUS SUBSET COMMAND
    # --------------------------------------------------------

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

        "--minimum-depth",
        str(DEPTH),

        "--maximum-depth",
        str(DEPTH),

        "--minimum-latitude",
        str(min_lat),

        "--maximum-latitude",
        str(max_lat),

        "--minimum-longitude",
        str(min_lon),

        "--maximum-longitude",
        str(max_lon),

        "--output-filename",
        nc_file,

        "--force-download",
    ]

    # --------------------------------------------------------
    # DOWNLOAD WITH RETRIES
    # --------------------------------------------------------

    download_success = False

    for attempt in range(1, 4):

        print()
        print(
            f"Copernicus download "
            f"attempt {attempt}/3..."
        )

        try:

            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=1800
            )

        except subprocess.TimeoutExpired:

            print(
                "ERROR: Copernicus request "
                "timed out."
            )

            continue

        if result.returncode == 0:

            if os.path.exists(nc_file):

                file_size = os.path.getsize(
                    nc_file
                )

                if file_size > 0:

                    download_success = True

                    print(
                        "Download successful."
                    )

                    print(
                        f"NetCDF size : "
                        f"{file_size / 1024 / 1024:.2f} MB"
                    )

                    break

            print(
                "Copernicus returned success "
                "but output file is missing."
            )

        else:

            print(
                "Copernicus error:"
            )

            print(
                result.stderr[-3000:]
            )

    if not download_success:

        print(
            f"\nFAILED LocationKey "
            f"{location_key}"
        )

        failed.append(
            location_key
        )

        continue

    # --------------------------------------------------------
    # OPEN NETCDF
    # --------------------------------------------------------

    try:

        print()
        print(
            "Opening NetCDF with "
            "netCDF4..."
        )

        ds = xr.open_dataset(
            nc_file,
            engine="netcdf4"
        )

        print(
            "NetCDF opened successfully."
        )

        print(
            f"Dimensions: {dict(ds.sizes)}"
        )

    except Exception as exc:

        print()
        print(
            "ERROR opening NetCDF:"
        )

        print(
            repr(exc)
        )

        print()
        print(
            f"NetCDF retained at:"
        )

        print(
            nc_file
        )

        failed.append(
            location_key
        )

        continue

    # --------------------------------------------------------
    # CHECK REQUIRED VARIABLES
    # --------------------------------------------------------

    required_variables = {
        "uo",
        "vo"
    }

    missing_variables = (
        required_variables
        - set(ds.data_vars)
    )

    if missing_variables:

        print(
            "ERROR: Missing variables:"
        )

        print(
            missing_variables
        )

        ds.close()

        failed.append(
            location_key
        )

        continue

    # --------------------------------------------------------
    # CONVERT TO DATAFRAME
    # --------------------------------------------------------

    try:

        df = ds[
            [
                "uo",
                "vo"
            ]
        ].to_dataframe(
            dim_order=[
                "time",
                "depth",
                "latitude",
                "longitude"
            ]
        ).reset_index()

    except Exception as exc:

        print(
            "ERROR converting NetCDF:"
        )

        print(
            repr(exc)
        )

        ds.close()

        failed.append(
            location_key
        )

        continue

    # We no longer need the xarray Dataset
    ds.close()

    # --------------------------------------------------------
    # TIME CLEANING
    # --------------------------------------------------------

    df["time"] = pd.to_datetime(
        df["time"]
    )

    df = df[
        (df["time"] >= pd.Timestamp(
            START_DATE
        ))
        &
        (df["time"] < pd.Timestamp(
            END_DATE
        ))
    ].copy()

    # --------------------------------------------------------
    # REMOVE INVALID CURRENT VALUES
    # --------------------------------------------------------

    df = df.dropna(
        subset=[
            "uo",
            "vo"
        ]
    ).copy()

    if df.empty:

        print(
            "ERROR: No valid ocean "
            "current observations."
        )

        failed.append(
            location_key
        )

        continue

    print()
    print(
        f"Valid hourly observations : "
        f"{len(df):,}"
    )

    # --------------------------------------------------------
    # FIND VALID GRID POINTS
    # --------------------------------------------------------

    coverage = (
        df.groupby(
            [
                "latitude",
                "longitude"
            ]
        )
        .agg(
            ValidHours=(
                "time",
                "count"
            )
        )
        .reset_index()
    )

    # Distance in degrees is sufficient
    # because we only compare nearby grid cells.
    coverage["Distance"] = np.sqrt(
        (
            coverage["latitude"]
            - target_lat
        ) ** 2
        +
        (
            coverage["longitude"]
            - target_lon
        ) ** 2
    )

    print()
    print(
        f"Available valid grid points : "
        f"{len(coverage)}"
    )

    # --------------------------------------------------------
    # PREFER FULL COVERAGE
    # --------------------------------------------------------

    complete = coverage[
        coverage["ValidHours"]
        >= EXPECTED_DAYS * 24
    ].copy()

    if not complete.empty:

        candidates = complete

        print(
            "Full-coverage grid points "
            "available."
        )

    else:

        # If no grid has full hourly coverage,
        # select the grid with maximum coverage.
        max_hours = coverage[
            "ValidHours"
        ].max()

        candidates = coverage[
            coverage["ValidHours"]
            == max_hours
        ].copy()

        print(
            "No fully covered grid point "
            "found."
        )

        print(
            f"Maximum valid hours: "
            f"{int(max_hours):,}"
        )

    # --------------------------------------------------------
    # SELECT NEAREST VALID GRID
    # --------------------------------------------------------

    best = (
        candidates
        .sort_values(
            [
                "Distance",
                "ValidHours"
            ],
            ascending=[
                True,
                False
            ]
        )
        .iloc[0]
    )

    best_lat = float(
        best["latitude"]
    )

    best_lon = float(
        best["longitude"]
    )

    valid_hours = int(
        best["ValidHours"]
    )

    distance = float(
        best["Distance"]
    )

    print()
    print(
        "Selected valid Copernicus grid:"
    )

    print(
        f"Target : "
        f"({target_lat}, {target_lon})"
    )

    print(
        f"Grid   : "
        f"({best_lat}, {best_lon})"
    )

    print(
        f"Distance : "
        f"{distance:.4f} degrees"
    )

    print(
        f"Valid hours : "
        f"{valid_hours:,}"
    )

    # --------------------------------------------------------
    # FILTER TO SELECTED GRID
    # --------------------------------------------------------

    selected = df[
        (df["latitude"] == best_lat)
        &
        (df["longitude"] == best_lon)
    ].copy()

    print()
    print(
        f"Selected hourly rows : "
        f"{len(selected):,}"
    )

    # --------------------------------------------------------
    # CURRENT SPEED
    # --------------------------------------------------------

    selected["CurrentSpeed"] = np.sqrt(
        selected["uo"] ** 2
        +
        selected["vo"] ** 2
    )

    # --------------------------------------------------------
    # DATE
    # --------------------------------------------------------

    selected["Date"] = (
        selected["time"]
        .dt.floor("D")
    )

    # --------------------------------------------------------
    # DAILY AGGREGATION
    # --------------------------------------------------------

    daily = (
        selected
        .groupby("Date")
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
                "uo",
                "mean"
            ),

            NorthwardCurrentMean=(
                "vo",
                "mean"
            ),

            EastwardCurrentMax=(
                "uo",
                "max"
            ),

            NorthwardCurrentMax=(
                "vo",
                "max"
            ),
        )
        .reset_index()
    )

    # --------------------------------------------------------
    # ADD KEYS
    # --------------------------------------------------------

    daily["LocationKey"] = (
        location_key
    )

    daily["DateKey"] = (
        daily["Date"]
        .dt.strftime("%Y%m%d")
        .astype(int)
    )

    # --------------------------------------------------------
    # FINAL COLUMN ORDER
    # --------------------------------------------------------

    daily = daily[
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
    ].copy()

    # --------------------------------------------------------
    # VALIDATION
    # --------------------------------------------------------

    duplicate_count = (
        daily
        .duplicated(
            [
                "LocationKey",
                "DateKey"
            ]
        )
        .sum()
    )

    null_count = (
        daily.isna()
        .sum()
        .sum()
    )

    min_date = (
        daily["DateKey"].min()
    )

    max_date = (
        daily["DateKey"].max()
    )

    print()
    print(
        "DAILY VALIDATION"
    )

    print(
        f"Rows              : "
        f"{len(daily):,}"
    )

    print(
        f"Expected rows     : "
        f"{EXPECTED_DAYS:,}"
    )

    print(
        f"Duplicate pairs   : "
        f"{duplicate_count}"
    )

    print(
        f"NULL cells        : "
        f"{null_count}"
    )

    print(
        f"Date range        : "
        f"{min_date} -> {max_date}"
    )

    # --------------------------------------------------------
    # STRICT VALIDATION
    # --------------------------------------------------------

    if len(daily) != EXPECTED_DAYS:

        print(
            "\nERROR:"
            f" Expected {EXPECTED_DAYS} "
            f"daily rows, got {len(daily)}."
        )

        failed.append(
            location_key
        )

        continue

    if duplicate_count != 0:

        print(
            "\nERROR: Duplicate "
            "Location-Date pairs."
        )

        failed.append(
            location_key
        )

        continue

    if null_count != 0:

        print(
            "\nERROR: NULL measurements."
        )

        failed.append(
            location_key
        )

        continue

    if min_date != 20220101:

        print(
            "\nERROR: Incorrect "
            "minimum DateKey."
        )

        failed.append(
            location_key
        )

        continue

    if max_date != 20251231:

        print(
            "\nERROR: Incorrect "
            "maximum DateKey."
        )

        failed.append(
            location_key
        )

        continue

    # --------------------------------------------------------
    # SAVE CORRECTED CSV
    # --------------------------------------------------------

    daily.to_csv(
        csv_file,
        index=False
    )

    print()
    print(
        "SUCCESS"
    )

    print(
        f"Saved CSV:"
    )

    print(
        csv_file
    )

    successful.append(
        location_key
    )


# ============================================================
# FINAL SUMMARY
# ============================================================

print()
print("=" * 70)
print("REPAIR SUMMARY")
print("=" * 70)

print(
    f"Successful : "
    f"{len(successful)}"
)

print(
    f"Failed     : "
    f"{len(failed)}"
)

if successful:

    print()
    print(
        "Successful LocationKeys:"
    )

    print(
        successful
    )

if failed:

    print()
    print(
        "Failed LocationKeys:"
    )

    print(
        failed
    )

print()
print(
    f"Correction files are in:"
)

print(
    OUTPUT_DIR
)

if len(successful) == 4:

    print()
    print(
        "ALL 4 LOCATIONS REPAIRED SUCCESSFULLY."
    )

else:

    print()
    print(
        "NOT ALL LOCATIONS WERE REPAIRED."
    )