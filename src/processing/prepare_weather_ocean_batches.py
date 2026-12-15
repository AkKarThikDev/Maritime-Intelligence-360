from pathlib import Path
import pandas as pd


# ============================================================
# WEATHER/OCEAN GEOGRAPHIC BATCH PLANNER - FINAL
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DIM_LOCATION_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "dimensions"
    / "dim_location.csv"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "weather_ocean"
    / "production"
)

BATCH_DIR = OUTPUT_DIR / "location_batches"

MANIFEST_FILE = (
    OUTPUT_DIR / "batch_manifest.csv"
)

# ============================================================
# CONFIGURATION
# ============================================================

SAMPLE_SIZE = 1000
RANDOM_STATE = 42

MAX_LOCATIONS_PER_BATCH = 10

# Coarse grouping
LAT_TILE_SIZE = 5.0
LON_TILE_SIZE = 5.0

# Actual Copernicus request limits
MAX_LAT_SPAN = 1.0
MAX_LON_SPAN = 1.0


# ============================================================
# SETUP
# ============================================================

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)

BATCH_DIR.mkdir(
    parents=True,
    exist_ok=True
)


print("=" * 70)
print("WEATHER/OCEAN GEOGRAPHIC BATCH PLANNER - FINAL")
print("=" * 70)


# ============================================================
# LOAD DIM LOCATION
# ============================================================

print("\nLoading DimLocation...")

locations = pd.read_csv(
    DIM_LOCATION_FILE
)

print(
    f"Total DimLocation rows: "
    f"{len(locations):,}"
)


# ============================================================
# VALIDATE COLUMNS
# ============================================================

required_columns = [
    "LocationKey",
    "Latitude",
    "Longitude"
]

missing_columns = [
    column
    for column in required_columns
    if column not in locations.columns
]

if missing_columns:
    raise ValueError(
        f"Missing required columns: "
        f"{missing_columns}"
    )


locations = locations[
    required_columns
].copy()


# ============================================================
# CLEAN
# ============================================================

locations["Latitude"] = pd.to_numeric(
    locations["Latitude"],
    errors="coerce"
)

locations["Longitude"] = pd.to_numeric(
    locations["Longitude"],
    errors="coerce"
)

locations = locations.dropna(
    subset=[
        "LocationKey",
        "Latitude",
        "Longitude"
    ]
)

locations = locations[
    locations["Latitude"].between(
        -90,
        90
    )
    &
    locations["Longitude"].between(
        -180,
        180
    )
].copy()

locations = locations.drop_duplicates(
    subset=["LocationKey"]
).reset_index(drop=True)


print(
    f"Valid geographic locations: "
    f"{len(locations):,}"
)


# ============================================================
# DETERMINISTIC SAMPLE
# ============================================================

if len(locations) < SAMPLE_SIZE:
    raise ValueError(
        f"Only {len(locations):,} valid locations "
        f"available; need {SAMPLE_SIZE:,}."
    )

sample = (
    locations
    .sample(
        n=SAMPLE_SIZE,
        random_state=RANDOM_STATE
    )
    .reset_index(drop=True)
)


print(
    f"Selected sample: "
    f"{len(sample):,}"
)


# ============================================================
# COARSE 5° GEOGRAPHIC TILES
# ============================================================

sample["LatTile"] = (
    sample["Latitude"]
    .floordiv(LAT_TILE_SIZE)
    .astype(int)
)

sample["LonTile"] = (
    sample["Longitude"]
    .floordiv(LON_TILE_SIZE)
    .astype(int)
)


# ============================================================
# CREATE FINAL BATCHES
# ============================================================

batch_records = []

batch_number = 0

grouped = sample.groupby(
    [
        "LatTile",
        "LonTile"
    ],
    sort=True
)


for (
    lat_tile,
    lon_tile
), group in grouped:

    # Sort geographically
    group = group.sort_values(
        [
            "Latitude",
            "Longitude",
            "LocationKey"
        ]
    ).reset_index(drop=True)

    current_batch = []

    current_min_lat = None
    current_max_lat = None
    current_min_lon = None
    current_max_lon = None

    for _, location in group.iterrows():

        lat = float(
            location["Latitude"]
        )

        lon = float(
            location["Longitude"]
        )

        # First location in current batch
        if not current_batch:

            current_batch = [
                location
            ]

            current_min_lat = lat
            current_max_lat = lat
            current_min_lon = lon
            current_max_lon = lon

            continue

        proposed_min_lat = min(
            current_min_lat,
            lat
        )

        proposed_max_lat = max(
            current_max_lat,
            lat
        )

        proposed_min_lon = min(
            current_min_lon,
            lon
        )

        proposed_max_lon = max(
            current_max_lon,
            lon
        )

        proposed_lat_span = (
            proposed_max_lat
            - proposed_min_lat
        )

        proposed_lon_span = (
            proposed_max_lon
            - proposed_min_lon
        )

        can_add = (
            len(current_batch)
            < MAX_LOCATIONS_PER_BATCH
            and
            proposed_lat_span
            <= MAX_LAT_SPAN
            and
            proposed_lon_span
            <= MAX_LON_SPAN
        )

        if can_add:

            current_batch.append(
                location
            )

            current_min_lat = (
                proposed_min_lat
            )

            current_max_lat = (
                proposed_max_lat
            )

            current_min_lon = (
                proposed_min_lon
            )

            current_max_lon = (
                proposed_max_lon
            )

        else:

            # Save current batch
            batch_number += 1

            batch_df = pd.DataFrame(
                current_batch
            )

            batch_id = (
                f"batch_{batch_number:04d}"
            )

            batch_file = (
                BATCH_DIR
                / f"{batch_id}.csv"
            )

            batch_df.to_csv(
                batch_file,
                index=False
            )

            batch_records.append(
                {
                    "BatchNumber":
                        batch_number,

                    "BatchID":
                        batch_id,

                    "BatchFile":
                        str(batch_file),

                    "LocationCount":
                        len(batch_df),

                    "MinLatitude":
                        batch_df[
                            "Latitude"
                        ].min(),

                    "MaxLatitude":
                        batch_df[
                            "Latitude"
                        ].max(),

                    "MinLongitude":
                        batch_df[
                            "Longitude"
                        ].min(),

                    "MaxLongitude":
                        batch_df[
                            "Longitude"
                        ].max(),

                    "LatitudeSpan":
                        batch_df[
                            "Latitude"
                        ].max()
                        -
                        batch_df[
                            "Latitude"
                        ].min(),

                    "LongitudeSpan":
                        batch_df[
                            "Longitude"
                        ].max()
                        -
                        batch_df[
                            "Longitude"
                        ].min(),

                    "LatTile":
                        lat_tile,

                    "LonTile":
                        lon_tile
                }
            )

            # Start new batch
            current_batch = [
                location
            ]

            current_min_lat = lat
            current_max_lat = lat
            current_min_lon = lon
            current_max_lon = lon

    # --------------------------------------------------------
    # Save final batch from this geographic tile
    # --------------------------------------------------------

    if current_batch:

        batch_number += 1

        batch_df = pd.DataFrame(
            current_batch
        )

        batch_id = (
            f"batch_{batch_number:04d}"
        )

        batch_file = (
            BATCH_DIR
            / f"{batch_id}.csv"
        )

        batch_df.to_csv(
            batch_file,
            index=False
        )

        batch_records.append(
            {
                "BatchNumber":
                    batch_number,

                "BatchID":
                    batch_id,

                "BatchFile":
                    str(batch_file),

                "LocationCount":
                    len(batch_df),

                "MinLatitude":
                    batch_df[
                        "Latitude"
                    ].min(),

                "MaxLatitude":
                    batch_df[
                        "Latitude"
                    ].max(),

                "MinLongitude":
                    batch_df[
                        "Longitude"
                    ].min(),

                "MaxLongitude":
                    batch_df[
                        "Longitude"
                    ].max(),

                "LatitudeSpan":
                    batch_df[
                        "Latitude"
                    ].max()
                    -
                    batch_df[
                        "Latitude"
                    ].min(),

                "LongitudeSpan":
                    batch_df[
                        "Longitude"
                    ].max()
                    -
                    batch_df[
                        "Longitude"
                    ].min(),

                "LatTile":
                    lat_tile,

                "LonTile":
                    lon_tile
            }
        )


# ============================================================
# CREATE MANIFEST
# ============================================================

manifest = pd.DataFrame(
    batch_records
)

manifest.to_csv(
    MANIFEST_FILE,
    index=False
)


# ============================================================
# VALIDATION
# ============================================================

locations_in_batches = (
    manifest["LocationCount"].sum()
)

if locations_in_batches != SAMPLE_SIZE:

    raise RuntimeError(
        "Batch validation failed. "
        f"Expected {SAMPLE_SIZE:,}, "
        f"got {locations_in_batches:,}."
    )


if (
    manifest["LatitudeSpan"]
    > MAX_LAT_SPAN
).any():

    raise RuntimeError(
        "A batch exceeds the maximum "
        "latitude span."
    )


if (
    manifest["LongitudeSpan"]
    > MAX_LON_SPAN
).any():

    raise RuntimeError(
        "A batch exceeds the maximum "
        "longitude span."
    )


if (
    manifest["LocationCount"]
    > MAX_LOCATIONS_PER_BATCH
).any():

    raise RuntimeError(
        "A batch exceeds the maximum "
        "location count."
    )


# ============================================================
# SUMMARY
# ============================================================

geographic_tiles = (
    sample[
        [
            "LatTile",
            "LonTile"
        ]
    ]
    .drop_duplicates()
    .shape[0]
)

print("\n" + "=" * 70)
print("FINAL BATCH PLAN SUMMARY")
print("=" * 70)

print(
    f"\nSelected locations : "
    f"{SAMPLE_SIZE:,}"
)

print(
    f"Total batches      : "
    f"{len(manifest):,}"
)

print(
    f"Geographic tiles   : "
    f"{geographic_tiles:,}"
)

print(
    f"Maximum batch size : "
    f"{manifest['LocationCount'].max():,}"
)

print(
    f"Minimum batch size : "
    f"{manifest['LocationCount'].min():,}"
)

print(
    f"Average batch size : "
    f"{manifest['LocationCount'].mean():.2f}"
)

print(
    f"Maximum lat span   : "
    f"{manifest['LatitudeSpan'].max():.4f}°"
)

print(
    f"Maximum lon span   : "
    f"{manifest['LongitudeSpan'].max():.4f}°"
)

print(
    f"Locations in plan  : "
    f"{locations_in_batches:,}"
)

print(
    f"\nManifest:"
)

print(
    MANIFEST_FILE
)


# ============================================================
# FIRST 10 BATCHES
# ============================================================

print("\n" + "-" * 70)
print("FIRST 10 BATCHES")
print("-" * 70)

display_columns = [
    "BatchID",
    "LocationCount",
    "MinLatitude",
    "MaxLatitude",
    "MinLongitude",
    "MaxLongitude",
    "LatitudeSpan",
    "LongitudeSpan"
]

print(
    manifest[
        display_columns
    ]
    .head(10)
    .to_string(
        index=False
    )
)


# ============================================================
# FIRST BATCH
# ============================================================

first_batch = manifest.iloc[0]

print("\n" + "-" * 70)
print("FIRST BATCH DETAIL")
print("-" * 70)

print(
    f"Batch ID       : "
    f"{first_batch['BatchID']}"
)

print(
    f"Locations      : "
    f"{first_batch['LocationCount']}"
)

print(
    f"Latitude range : "
    f"{first_batch['MinLatitude']:.6f} → "
    f"{first_batch['MaxLatitude']:.6f}"
)

print(
    f"Longitude range: "
    f"{first_batch['MinLongitude']:.6f} → "
    f"{first_batch['MaxLongitude']:.6f}"
)

print(
    f"Latitude span  : "
    f"{first_batch['LatitudeSpan']:.6f}°"
)

print(
    f"Longitude span : "
    f"{first_batch['LongitudeSpan']:.6f}°"
)

print(
    f"Batch file     : "
    f"{first_batch['BatchFile']}"
)


# ============================================================
# COMPLETE
# ============================================================

print("\n" + "=" * 70)
print("FINAL BATCH PLANNING COMPLETE")
print("=" * 70)