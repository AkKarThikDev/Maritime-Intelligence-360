import os
import pandas as pd
import numpy as np


# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..")
)

FACT_FILE = os.path.join(
    BASE_DIR,
    "data",
    "processed",
    "gfw",
    "fact_vessel_activity",
    "fact_vessel_activity_clean.csv"
)

DIMENSION_DIR = os.path.join(
    BASE_DIR,
    "data",
    "processed",
    "dimensions"
)

CHUNK_SIZE = 200_000


# ============================================================
# CREATE OUTPUT DIRECTORY
# ============================================================

os.makedirs(
    DIMENSION_DIR,
    exist_ok=True
)


# ============================================================
# CHECK INPUT
# ============================================================

if not os.path.exists(FACT_FILE):
    raise FileNotFoundError(
        f"\nFact file not found:\n{FACT_FILE}"
    )


# ============================================================
# START
# ============================================================

print("=" * 70)
print("CREATE MARITIME DIMENSION TABLES")
print("=" * 70)

print("\nSource:")
print(FACT_FILE)

print("\nOutput directory:")
print(DIMENSION_DIR)


# ============================================================
# READ COLUMN STRUCTURE
# ============================================================

sample = pd.read_csv(
    FACT_FILE,
    nrows=5,
    low_memory=False
)

columns = sample.columns.tolist()

print("\nSource columns:")

for column in columns:
    print(f"  - {column}")


# ============================================================
# STORAGE FOR DIMENSION VALUES
# ============================================================

# Vessel
vessel_records = {}

# Vessel type
vessel_types = set()

# Gear type
gear_types = set()

# Country / flag
countries = set()

# Location
locations = set()


# ============================================================
# PROCESS FACT TABLE IN CHUNKS
# ============================================================

print("\n" + "=" * 70)
print("EXTRACTING DIMENSION VALUES")
print("=" * 70)

total_rows = 0
chunk_number = 0


for chunk in pd.read_csv(
    FACT_FILE,
    chunksize=CHUNK_SIZE,
    low_memory=False
):

    chunk_number += 1
    total_rows += len(chunk)

    print(
        f"Chunk {chunk_number:03d} | "
        f"Rows processed: {total_rows:,}"
    )

    # --------------------------------------------------------
    # NORMALIZE CATEGORICAL VALUES
    # --------------------------------------------------------

    for column in [
        "vesselId",
        "mmsi",
        "imo",
        "shipName",
        "callsign",
        "flag",
        "vesselType",
        "geartype"
    ]:

        if column in chunk.columns:

            chunk[column] = (
                chunk[column]
                .astype("string")
                .str.strip()
            )

            # Convert empty strings to proper missing values
            chunk[column] = chunk[column].replace(
                {"": pd.NA}
            )

    # --------------------------------------------------------
    # DIM VESSEL
    # --------------------------------------------------------

    vessel_columns = [
        "vesselId",
        "mmsi",
        "imo",
        "shipName",
        "callsign",
        "flag",
        "vesselType",
        "geartype"
    ]

    available_vessel_columns = [
        column
        for column in vessel_columns
        if column in chunk.columns
    ]

    vessel_chunk = chunk[
        available_vessel_columns
    ].copy()

    if "vesselId" in vessel_chunk.columns:

        vessel_chunk = vessel_chunk.dropna(
            subset=["vesselId"]
        )

        vessel_chunk = vessel_chunk.drop_duplicates(
            subset=["vesselId"]
        )

        for row in vessel_chunk.itertuples(
            index=False,
            name=None
        ):

            record = dict(
                zip(
                    vessel_chunk.columns,
                    row
                )
            )

            vessel_id = record["vesselId"]

            if vessel_id not in vessel_records:
                vessel_records[vessel_id] = record

    # --------------------------------------------------------
    # DIM VESSEL TYPE
    # --------------------------------------------------------

    if "vesselType" in chunk.columns:

        values = (
            chunk["vesselType"]
            .dropna()
            .astype(str)
            .str.strip()
        )

        values = values[values != ""]

        vessel_types.update(
            values.unique()
        )

    # --------------------------------------------------------
    # DIM GEAR TYPE
    # --------------------------------------------------------

    if "geartype" in chunk.columns:

        values = (
            chunk["geartype"]
            .dropna()
            .astype(str)
            .str.strip()
        )

        values = values[values != ""]

        gear_types.update(
            values.unique()
        )

    # --------------------------------------------------------
    # DIM COUNTRY
    # --------------------------------------------------------

    if "flag" in chunk.columns:

        values = (
            chunk["flag"]
            .dropna()
            .astype(str)
            .str.strip()
        )

        values = values[values != ""]

        countries.update(
            values.unique()
        )

    # --------------------------------------------------------
    # DIM LOCATION
    # --------------------------------------------------------

    if "lat" in chunk.columns and "lon" in chunk.columns:

        location_chunk = chunk[
            ["lat", "lon"]
        ].copy()

        location_chunk["lat"] = (
            pd.to_numeric(
                location_chunk["lat"],
                errors="coerce"
            )
            .round(2)
        )

        location_chunk["lon"] = (
            pd.to_numeric(
                location_chunk["lon"],
                errors="coerce"
            )
            .round(2)
        )

        location_chunk = location_chunk.dropna()

        locations.update(
            zip(
                location_chunk["lat"],
                location_chunk["lon"]
            )
        )


# ============================================================
# DIM VESSEL
# ============================================================

print("\n" + "=" * 70)
print("BUILDING DIM VESSEL")
print("=" * 70)

dim_vessel = pd.DataFrame(
    list(vessel_records.values())
)

if not dim_vessel.empty:

    dim_vessel.insert(
        0,
        "VesselKey",
        range(
            1,
            len(dim_vessel) + 1
        )
    )

    preferred_columns = [
        "VesselKey",
        "vesselId",
        "mmsi",
        "imo",
        "shipName",
        "callsign",
        "flag",
        "vesselType",
        "geartype"
    ]

    final_columns = [
        column
        for column in preferred_columns
        if column in dim_vessel.columns
    ]

    dim_vessel = dim_vessel[
        final_columns
    ]

else:

    dim_vessel = pd.DataFrame(
        columns=[
            "VesselKey",
            "vesselId",
            "mmsi",
            "imo",
            "shipName",
            "callsign",
            "flag",
            "vesselType",
            "geartype"
        ]
    )


vessel_file = os.path.join(
    DIMENSION_DIR,
    "dim_vessel.csv"
)

dim_vessel.to_csv(
    vessel_file,
    index=False
)

print(
    f"DimVessel rows: "
    f"{len(dim_vessel):,}"
)

print(vessel_file)


# ============================================================
# DIM VESSEL TYPE
# ============================================================

print("\n" + "=" * 70)
print("BUILDING DIM VESSEL TYPE")
print("=" * 70)

sorted_vessel_types = sorted(
    vessel_types
)

# Key 0 = UNKNOWN
dim_vessel_type = pd.DataFrame(
    {
        "VesselTypeKey": range(
            1,
            len(sorted_vessel_types) + 1
        ),
        "VesselType": sorted_vessel_types
    }
)

unknown_vessel_type = pd.DataFrame(
    [
        {
            "VesselTypeKey": 0,
            "VesselType": "UNKNOWN"
        }
    ]
)

dim_vessel_type = pd.concat(
    [
        unknown_vessel_type,
        dim_vessel_type
    ],
    ignore_index=True
)

dim_vessel_type = dim_vessel_type[
    [
        "VesselTypeKey",
        "VesselType"
    ]
]


vessel_type_file = os.path.join(
    DIMENSION_DIR,
    "dim_vessel_type.csv"
)

dim_vessel_type.to_csv(
    vessel_type_file,
    index=False
)

print(
    f"DimVesselType rows: "
    f"{len(dim_vessel_type):,}"
)

print("UNKNOWN key: 0")
print(vessel_type_file)


# ============================================================
# DIM GEAR TYPE
# ============================================================

print("\n" + "=" * 70)
print("BUILDING DIM GEAR TYPE")
print("=" * 70)

sorted_gears = sorted(
    gear_types
)

dim_gear_type = pd.DataFrame(
    {
        "GearTypeKey": range(
            1,
            len(sorted_gears) + 1
        ),
        "GearType": sorted_gears
    }
)

# Key 0 = UNKNOWN
unknown_gear_type = pd.DataFrame(
    [
        {
            "GearTypeKey": 0,
            "GearType": "UNKNOWN"
        }
    ]
)

dim_gear_type = pd.concat(
    [
        unknown_gear_type,
        dim_gear_type
    ],
    ignore_index=True
)

dim_gear_type = dim_gear_type[
    [
        "GearTypeKey",
        "GearType"
    ]
]


gear_file = os.path.join(
    DIMENSION_DIR,
    "dim_gear_type.csv"
)

dim_gear_type.to_csv(
    gear_file,
    index=False
)

print(
    f"DimGearType rows: "
    f"{len(dim_gear_type):,}"
)

print("UNKNOWN key: 0")
print(gear_file)


# ============================================================
# DIM COUNTRY
# ============================================================

print("\n" + "=" * 70)
print("BUILDING DIM COUNTRY")
print("=" * 70)

sorted_countries = sorted(
    countries
)

dim_country = pd.DataFrame(
    {
        "CountryKey": range(
            1,
            len(sorted_countries) + 1
        ),
        "CountryCode": sorted_countries
    }
)

# Key 0 = UNKNOWN
unknown_country = pd.DataFrame(
    [
        {
            "CountryKey": 0,
            "CountryCode": "UNKNOWN"
        }
    ]
)

dim_country = pd.concat(
    [
        unknown_country,
        dim_country
    ],
    ignore_index=True
)

dim_country = dim_country[
    [
        "CountryKey",
        "CountryCode"
    ]
]


country_file = os.path.join(
    DIMENSION_DIR,
    "dim_country.csv"
)

dim_country.to_csv(
    country_file,
    index=False
)

print(
    f"DimCountry rows: "
    f"{len(dim_country):,}"
)

print("UNKNOWN key: 0")
print(country_file)


# ============================================================
# DIM LOCATION
# ============================================================

print("\n" + "=" * 70)
print("BUILDING DIM LOCATION")
print("=" * 70)

sorted_locations = sorted(
    locations
)

dim_location = pd.DataFrame(
    sorted_locations,
    columns=[
        "Latitude",
        "Longitude"
    ]
)

dim_location.insert(
    0,
    "LocationKey",
    range(
        1,
        len(dim_location) + 1
    )
)


location_file = os.path.join(
    DIMENSION_DIR,
    "dim_location.csv"
)

dim_location.to_csv(
    location_file,
    index=False
)

print(
    f"DimLocation rows: "
    f"{len(dim_location):,}"
)

print(location_file)


# ============================================================
# DIM DATE
# ============================================================

print("\n" + "=" * 70)
print("BUILDING DIM DATE")
print("=" * 70)

date_range = pd.date_range(
    start="2019-01-01",
    end="2025-12-31",
    freq="D"
)

dim_date = pd.DataFrame(
    {
        "DateKey": date_range.strftime(
            "%Y%m%d"
        ).astype(int),

        "Date": date_range,

        "Year": date_range.year,

        "Quarter": (
            "Q"
            + date_range.quarter.astype(str)
        ),

        "MonthNumber": date_range.month,

        "MonthName": date_range.month_name(),

        "MonthShort": date_range.strftime(
            "%b"
        ),

        "WeekNumber": (
            date_range
            .isocalendar()
            .week
            .astype(int)
        ),

        "Day": date_range.day,

        "DayName": date_range.day_name(),

        "DayOfWeek": (
            date_range.dayofweek + 1
        ),

        "IsWeekend": (
            date_range.dayofweek >= 5
        )
    }
)


date_file = os.path.join(
    DIMENSION_DIR,
    "dim_date.csv"
)

dim_date.to_csv(
    date_file,
    index=False
)

print(
    f"DimDate rows: "
    f"{len(dim_date):,}"
)

print(date_file)


# ============================================================
# FINAL SUMMARY
# ============================================================

print("\n" + "=" * 70)
print("DIMENSION CREATION COMPLETE")
print("=" * 70)

print(
    f"\nDimVessel       : "
    f"{len(dim_vessel):,}"
)

print(
    f"DimVesselType   : "
    f"{len(dim_vessel_type):,}"
)

print(
    f"DimGearType     : "
    f"{len(dim_gear_type):,}"
)

print(
    f"DimCountry      : "
    f"{len(dim_country):,}"
)

print(
    f"DimLocation     : "
    f"{len(dim_location):,}"
)

print(
    f"DimDate         : "
    f"{len(dim_date):,}"
)

print("\nUNKNOWN dimension keys:")
print("  VesselType = 0")
print("  GearType   = 0")
print("  Country    = 0")

print("\nOutput directory:")
print(DIMENSION_DIR)

print("\nSTATUS: PASS")