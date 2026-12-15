import os
import pandas as pd
import numpy as np


# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..")
)

FACT_INPUT = os.path.join(
    BASE_DIR,
    "data",
    "processed",
    "gfw",
    "fact_vessel_activity",
    "fact_vessel_activity_clean.csv"
)

DIM_DIR = os.path.join(
    BASE_DIR,
    "data",
    "processed",
    "dimensions"
)

OUTPUT_DIR = os.path.join(
    BASE_DIR,
    "data",
    "processed",
    "gfw",
    "fact_vessel_activity"
)

FACT_OUTPUT = os.path.join(
    OUTPUT_DIR,
    "fact_vessel_activity_final.csv"
)

CHUNK_SIZE = 200_000


# ============================================================
# DIMENSION FILES
# ============================================================

DIM_VESSEL = os.path.join(
    DIM_DIR,
    "dim_vessel.csv"
)

DIM_VESSEL_TYPE = os.path.join(
    DIM_DIR,
    "dim_vessel_type.csv"
)

DIM_GEAR_TYPE = os.path.join(
    DIM_DIR,
    "dim_gear_type.csv"
)

DIM_COUNTRY = os.path.join(
    DIM_DIR,
    "dim_country.csv"
)

DIM_LOCATION = os.path.join(
    DIM_DIR,
    "dim_location.csv"
)

DIM_DATE = os.path.join(
    DIM_DIR,
    "dim_date.csv"
)


# ============================================================
# START
# ============================================================

print("=" * 70)
print("CREATE FINAL FACT VESSEL ACTIVITY")
print("=" * 70)


# ============================================================
# CHECK FILES
# ============================================================

required_files = [
    FACT_INPUT,
    DIM_VESSEL,
    DIM_VESSEL_TYPE,
    DIM_GEAR_TYPE,
    DIM_COUNTRY,
    DIM_LOCATION,
    DIM_DATE
]

for file_path in required_files:

    if not os.path.exists(file_path):

        raise FileNotFoundError(
            f"\nRequired file not found:\n{file_path}"
        )


os.makedirs(
    OUTPUT_DIR,
    exist_ok=True
)


# ============================================================
# REMOVE OLD OUTPUT
# ============================================================

if os.path.exists(FACT_OUTPUT):

    print("\nExisting final fact table found.")

    answer = input(
        "Delete and recreate it? (yes/no): "
    ).strip().lower()

    if answer != "yes":

        print("\nOperation cancelled.")
        raise SystemExit

    os.remove(FACT_OUTPUT)

    print("Old final fact table removed.")


# ============================================================
# LOAD DIMENSIONS
# ============================================================

print("\n" + "=" * 70)
print("LOADING DIMENSIONS")
print("=" * 70)


# ------------------------------------------------------------
# DimVessel
# ------------------------------------------------------------

print("\nLoading DimVessel...")

dim_vessel = pd.read_csv(
    DIM_VESSEL,
    low_memory=False
)

dim_vessel = dim_vessel[
    [
        "VesselKey",
        "vesselId"
    ]
].dropna(
    subset=["vesselId"]
)

dim_vessel["vesselId"] = (
    dim_vessel["vesselId"]
    .astype(str)
    .str.strip()
)

vessel_lookup = dict(
    zip(
        dim_vessel["vesselId"],
        dim_vessel["VesselKey"]
    )
)

print(
    f"DimVessel loaded: "
    f"{len(dim_vessel):,}"
)


# ------------------------------------------------------------
# DimVesselType
# ------------------------------------------------------------

print("\nLoading DimVesselType...")

dim_vessel_type = pd.read_csv(
    DIM_VESSEL_TYPE,
    low_memory=False
)

dim_vessel_type["VesselType"] = (
    dim_vessel_type["VesselType"]
    .astype(str)
    .str.strip()
)

vessel_type_lookup = dict(
    zip(
        dim_vessel_type["VesselType"],
        dim_vessel_type["VesselTypeKey"]
    )
)

print(
    f"DimVesselType loaded: "
    f"{len(dim_vessel_type):,}"
)

print(
    f"UNKNOWN VesselTypeKey: "
    f"{vessel_type_lookup.get('UNKNOWN', 'NOT FOUND')}"
)


# ------------------------------------------------------------
# DimGearType
# ------------------------------------------------------------

print("\nLoading DimGearType...")

dim_gear_type = pd.read_csv(
    DIM_GEAR_TYPE,
    low_memory=False
)

dim_gear_type["GearType"] = (
    dim_gear_type["GearType"]
    .astype(str)
    .str.strip()
)

gear_lookup = dict(
    zip(
        dim_gear_type["GearType"],
        dim_gear_type["GearTypeKey"]
    )
)

print(
    f"DimGearType loaded: "
    f"{len(dim_gear_type):,}"
)

print(
    f"UNKNOWN GearTypeKey: "
    f"{gear_lookup.get('UNKNOWN', 'NOT FOUND')}"
)


# ------------------------------------------------------------
# DimCountry
# ------------------------------------------------------------

print("\nLoading DimCountry...")

dim_country = pd.read_csv(
    DIM_COUNTRY,
    low_memory=False
)

dim_country["CountryCode"] = (
    dim_country["CountryCode"]
    .astype(str)
    .str.strip()
)

country_lookup = dict(
    zip(
        dim_country["CountryCode"],
        dim_country["CountryKey"]
    )
)

print(
    f"DimCountry loaded: "
    f"{len(dim_country):,}"
)

print(
    f"UNKNOWN CountryKey: "
    f"{country_lookup.get('UNKNOWN', 'NOT FOUND')}"
)


# ------------------------------------------------------------
# DimLocation
# ------------------------------------------------------------

print("\nLoading DimLocation...")

dim_location = pd.read_csv(
    DIM_LOCATION,
    low_memory=False
)

dim_location["Latitude"] = (
    pd.to_numeric(
        dim_location["Latitude"],
        errors="coerce"
    )
    .round(2)
)

dim_location["Longitude"] = (
    pd.to_numeric(
        dim_location["Longitude"],
        errors="coerce"
    )
    .round(2)
)

location_lookup = dict(
    zip(
        zip(
            dim_location["Latitude"],
            dim_location["Longitude"]
        ),
        dim_location["LocationKey"]
    )
)

print(
    f"DimLocation loaded: "
    f"{len(dim_location):,}"
)


# ------------------------------------------------------------
# DimDate
# ------------------------------------------------------------

print("\nLoading DimDate...")

dim_date = pd.read_csv(
    DIM_DATE,
    low_memory=False
)

dim_date["Date"] = pd.to_datetime(
    dim_date["Date"],
    errors="coerce"
)

date_lookup = dict(
    zip(
        dim_date["Date"].dt.strftime(
            "%Y-%m-%d"
        ),
        dim_date["DateKey"]
    )
)

print(
    f"DimDate loaded: "
    f"{len(dim_date):,}"
)


# ============================================================
# VERIFY UNKNOWN MEMBERS
# ============================================================

print("\n" + "=" * 70)
print("VERIFYING UNKNOWN DIMENSION MEMBERS")
print("=" * 70)

if country_lookup.get("UNKNOWN") != 0:
    raise ValueError(
        "DimCountry must contain CountryKey = 0 for UNKNOWN."
    )

if vessel_type_lookup.get("UNKNOWN") != 0:
    raise ValueError(
        "DimVesselType must contain VesselTypeKey = 0 for UNKNOWN."
    )

if gear_lookup.get("UNKNOWN") != 0:
    raise ValueError(
        "DimGearType must contain GearTypeKey = 0 for UNKNOWN."
    )

print("Country UNKNOWN key     : 0")
print("VesselType UNKNOWN key  : 0")
print("GearType UNKNOWN key    : 0")

print("UNKNOWN dimension members verified.")


# ============================================================
# PROCESS FACT TABLE
# ============================================================

print("\n" + "=" * 70)
print("PROCESSING FACT TABLE")
print("=" * 70)

total_rows = 0
output_rows = 0

# Actual mapping failures
missing_vessel = 0
missing_date = 0
missing_country = 0
missing_vessel_type = 0
missing_gear = 0
missing_location = 0

# Source NULLs assigned to UNKNOWN
unknown_country = 0
unknown_vessel_type = 0
unknown_gear = 0

chunk_number = 0

first_output = True


for chunk in pd.read_csv(
    FACT_INPUT,
    chunksize=CHUNK_SIZE,
    low_memory=False
):

    chunk_number += 1

    total_rows += len(chunk)

    print(
        f"\nChunk {chunk_number:03d} | "
        f"Rows: {len(chunk):,} | "
        f"Total: {total_rows:,}"
    )


    # ========================================================
    # NORMALIZE IDENTIFIERS
    # ========================================================

    chunk["vesselId"] = (
        chunk["vesselId"]
        .astype("string")
        .str.strip()
    )

    chunk["flag"] = (
        chunk["flag"]
        .astype("string")
        .str.strip()
    )

    chunk["vesselType"] = (
        chunk["vesselType"]
        .astype("string")
        .str.strip()
    )

    chunk["geartype"] = (
        chunk["geartype"]
        .astype("string")
        .str.strip()
    )


    # Convert empty strings to missing values
    chunk["flag"] = chunk["flag"].replace(
        {"": pd.NA}
    )

    chunk["vesselType"] = chunk["vesselType"].replace(
        {"": pd.NA}
    )

    chunk["geartype"] = chunk["geartype"].replace(
        {"": pd.NA}
    )


    # ========================================================
    # DATE KEY
    # ========================================================

    date_values = pd.to_datetime(
        chunk["date"],
        errors="coerce"
    )

    date_strings = date_values.dt.strftime(
        "%Y-%m-%d"
    )

    chunk["DateKey"] = (
        date_strings.map(date_lookup)
    )

    missing_date += int(
        chunk["DateKey"].isna().sum()
    )


    # ========================================================
    # VESSEL KEY
    # ========================================================

    chunk["VesselKey"] = (
        chunk["vesselId"]
        .map(vessel_lookup)
    )

    missing_vessel += int(
        chunk["VesselKey"].isna().sum()
    )


    # ========================================================
    # COUNTRY KEY
    # ========================================================

    source_country_missing = (
        chunk["flag"].isna()
    )

    unknown_country += int(
        source_country_missing.sum()
    )

    chunk["CountryKey"] = (
        chunk["flag"]
        .map(country_lookup)
        .fillna(0)
        .astype(np.int64)
    )

    # Check for genuine mapping failure.
    # Any non-null source value should map to a real key.
    country_mapping_failure = (
        chunk["flag"].notna()
        & (chunk["CountryKey"] == 0)
    )

    missing_country += int(
        country_mapping_failure.sum()
    )


    # ========================================================
    # VESSEL TYPE KEY
    # ========================================================

    source_vessel_type_missing = (
        chunk["vesselType"].isna()
    )

    unknown_vessel_type += int(
        source_vessel_type_missing.sum()
    )

    chunk["VesselTypeKey"] = (
        chunk["vesselType"]
        .map(vessel_type_lookup)
        .fillna(0)
        .astype(np.int64)
    )

    vessel_type_mapping_failure = (
        chunk["vesselType"].notna()
        & (chunk["VesselTypeKey"] == 0)
    )

    missing_vessel_type += int(
        vessel_type_mapping_failure.sum()
    )


    # ========================================================
    # GEAR TYPE KEY
    # ========================================================

    source_gear_missing = (
        chunk["geartype"].isna()
    )

    unknown_gear += int(
        source_gear_missing.sum()
    )

    chunk["GearTypeKey"] = (
        chunk["geartype"]
        .map(gear_lookup)
        .fillna(0)
        .astype(np.int64)
    )

    gear_mapping_failure = (
        chunk["geartype"].notna()
        & (chunk["GearTypeKey"] == 0)
    )

    missing_gear += int(
        gear_mapping_failure.sum()
    )


    # ========================================================
    # LOCATION KEY
    # ========================================================

    lat = pd.to_numeric(
        chunk["lat"],
        errors="coerce"
    ).round(2)

    lon = pd.to_numeric(
        chunk["lon"],
        errors="coerce"
    ).round(2)

    location_tuples = list(
        zip(
            lat,
            lon
        )
    )

    chunk["LocationKey"] = [
        location_lookup.get(
            location
        )
        for location in location_tuples
    ]

    missing_location += int(
        chunk["LocationKey"].isna().sum()
    )


    # ========================================================
    # FINAL FACT COLUMNS
    # ========================================================

    final_columns = [
        "DateKey",
        "VesselKey",
        "CountryKey",
        "VesselTypeKey",
        "GearTypeKey",
        "LocationKey",
        "hours",
        "lat",
        "lon",
        "entryTimestamp",
        "exitTimestamp",
        "firstTransmissionDate",
        "lastTransmissionDate"
    ]

    final_chunk = chunk[
        final_columns
    ].copy()


    # ========================================================
    # ACTIVITY KEY
    # ========================================================

    final_chunk.insert(
        0,
        "ActivityKey",
        np.arange(
            output_rows + 1,
            output_rows + 1 + len(final_chunk),
            dtype=np.int64
        )
    )


    # ========================================================
    # WRITE
    # ========================================================

    final_chunk.to_csv(
        FACT_OUTPUT,
        mode="w" if first_output else "a",
        header=first_output,
        index=False
    )

    first_output = False

    output_rows += len(final_chunk)

    print(
        f"Output rows: "
        f"{output_rows:,}"
    )


# ============================================================
# FINAL SUMMARY
# ============================================================

print("\n" + "=" * 70)
print("FACT STAR-SCHEMA CREATION COMPLETE")
print("=" * 70)

print(
    f"\nInput rows              : "
    f"{total_rows:,}"
)

print(
    f"Output rows             : "
    f"{output_rows:,}"
)


# ============================================================
# FOREIGN KEY MAPPING RESULTS
# ============================================================

print("\nForeign-key mapping failures:")
print(
    f"  VesselKey             : "
    f"{missing_vessel:,}"
)

print(
    f"  DateKey               : "
    f"{missing_date:,}"
)

print(
    f"  CountryKey            : "
    f"{missing_country:,}"
)

print(
    f"  VesselTypeKey         : "
    f"{missing_vessel_type:,}"
)

print(
    f"  GearTypeKey            : "
    f"{missing_gear:,}"
)

print(
    f"  LocationKey           : "
    f"{missing_location:,}"
)


# ============================================================
# UNKNOWN ASSIGNMENTS
# ============================================================

print("\nSource NULL values assigned to UNKNOWN:")
print(
    f"  Country UNKNOWN       : "
    f"{unknown_country:,}"
)

print(
    f"  VesselType UNKNOWN    : "
    f"{unknown_vessel_type:,}"
)

print(
    f"  GearType UNKNOWN      : "
    f"{unknown_gear:,}"
)


# ============================================================
# OUTPUT FILE CHECK
# ============================================================

if not os.path.exists(FACT_OUTPUT):

    raise FileNotFoundError(
        "Final fact table was not created."
    )

output_size_gb = (
    os.path.getsize(FACT_OUTPUT)
    / (1024 ** 3)
)

print(
    f"\nOutput size             : "
    f"{output_size_gb:.2f} GB"
)

print(
    f"\nOutput file:\n"
    f"{FACT_OUTPUT}"
)


# ============================================================
# FINAL STATUS
# ============================================================

if (
    total_rows == output_rows
    and missing_vessel == 0
    and missing_date == 0
    and missing_country == 0
    and missing_vessel_type == 0
    and missing_gear == 0
    and missing_location == 0
):

    print("\nSTATUS: PASS")

    print(
        "\nFactVesselActivity successfully "
        "converted to the star-schema format."
    )

    print(
        "\nAll foreign-key mappings are valid."
    )

    print(
        "Source NULL categorical values were "
        "correctly assigned to UNKNOWN key 0."
    )

else:

    print("\nSTATUS: REVIEW REQUIRED")

    print(
        "\nOne or more foreign-key mappings "
        "failed."
    )


print("=" * 70)