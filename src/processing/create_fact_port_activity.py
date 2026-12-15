import json
import pandas as pd
from pathlib import Path


# ============================================================
# PATHS
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_FILE = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "gfw"
    / "port_activity"
    / "vessel_test"
    / "port_activity_test_all.json"
)

DIM_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "dimensions"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "gfw"
    / "port_activity"
)

OUTPUT_FILE = (
    OUTPUT_DIR
    / "fact_port_activity.csv"
)

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# ============================================================
# LOAD SOURCE
# ============================================================

print("=" * 80)
print("CREATING FACT_PORT_ACTIVITY")
print("=" * 80)

print(f"\nInput file:\n{INPUT_FILE}")

if not INPUT_FILE.exists():
    raise FileNotFoundError(
        f"Input file not found:\n{INPUT_FILE}"
    )

with open(
    INPUT_FILE,
    "r",
    encoding="utf-8"
) as f:

    data = json.load(f)

entries = data.get(
    "entries",
    []
)

print(
    f"Source events : {len(entries):,}"
)


# ============================================================
# LOAD DIMENSIONS
# ============================================================

print("\nLoading dimensions...")

dim_date = pd.read_csv(
    DIM_DIR / "dim_date.csv"
)

dim_vessel = pd.read_csv(
    DIM_DIR / "dim_vessel.csv"
)

dim_country = pd.read_csv(
    DIM_DIR / "dim_country.csv"
)

dim_vessel_type = pd.read_csv(
    DIM_DIR / "dim_vessel_type.csv"
)

dim_port = pd.read_csv(
    DIM_DIR / "dim_port.csv"
)


print(
    f"DimDate        : {len(dim_date):,}"
)

print(
    f"DimVessel      : {len(dim_vessel):,}"
)

print(
    f"DimCountry     : {len(dim_country):,}"
)

print(
    f"DimVesselType  : {len(dim_vessel_type):,}"
)

print(
    f"DimPort        : {len(dim_port):,}"
)


# ============================================================
# CREATE LOOKUP DICTIONARIES
# ============================================================

# ------------------------------------------------------------
# Date lookup
# ------------------------------------------------------------

dim_date["Date"] = pd.to_datetime(
    dim_date["Date"]
).dt.date

date_lookup = dict(
    zip(
        dim_date["Date"],
        dim_date["DateKey"]
    )
)


# ------------------------------------------------------------
# Vessel lookup
# ------------------------------------------------------------

vessel_lookup = dict(
    zip(
        dim_vessel["vesselId"]
        .astype(str),
        dim_vessel["VesselKey"]
    )
)


# ------------------------------------------------------------
# Country lookup
# ------------------------------------------------------------

country_lookup = dict(
    zip(
        dim_country["CountryCode"]
        .astype(str)
        .str.upper(),
        dim_country["CountryKey"]
    )
)


# ------------------------------------------------------------
# Vessel type lookup
# ------------------------------------------------------------

vessel_type_lookup = dict(
    zip(
        dim_vessel_type["VesselType"]
        .astype(str)
        .str.upper(),
        dim_vessel_type["VesselTypeKey"]
    )
)


# ------------------------------------------------------------
# Port lookup
# ------------------------------------------------------------

port_lookup = dict(
    zip(
        dim_port["PortID"]
        .astype(str),
        dim_port["PortKey"]
    )
)


# ============================================================
# UNKNOWN KEYS
# ============================================================

UNKNOWN_COUNTRY_KEY = int(
    dim_country.loc[
        dim_country["CountryCode"]
        .astype(str)
        .str.upper()
        == "UNKNOWN",
        "CountryKey"
    ].iloc[0]
) if (
    dim_country["CountryCode"]
    .astype(str)
    .str.upper()
    == "UNKNOWN"
).any() else 0


UNKNOWN_VESSEL_TYPE_KEY = int(
    dim_vessel_type.loc[
        dim_vessel_type["VesselType"]
        .astype(str)
        .str.upper()
        == "UNKNOWN",
        "VesselTypeKey"
    ].iloc[0]
) if (
    dim_vessel_type["VesselType"]
    .astype(str)
    .str.upper()
    == "UNKNOWN"
).any() else 0


UNKNOWN_PORT_KEY = 0


print(
    f"\nUnknown CountryKey    : "
    f"{UNKNOWN_COUNTRY_KEY}"
)

print(
    f"Unknown VesselTypeKey : "
    f"{UNKNOWN_VESSEL_TYPE_KEY}"
)

print(
    f"Unknown PortKey       : "
    f"{UNKNOWN_PORT_KEY}"
)


# ============================================================
# BUILD FACT RECORDS
# ============================================================

records = []

missing_vessels = set()
missing_countries = set()
missing_vessel_types = set()
missing_start_ports = set()
missing_end_ports = set()
missing_dates = set()


for entry in entries:

    # ========================================================
    # BASIC EVENT INFORMATION
    # ========================================================

    event_id = entry.get(
        "id"
    )

    event_type = entry.get(
        "type"
    )

    start_timestamp = entry.get(
        "start"
    )

    end_timestamp = entry.get(
        "end"
    )

    position = entry.get(
        "position",
        {}
    )

    vessel = entry.get(
        "vessel",
        {}
    )

    port_visit = entry.get(
        "port_visit",
        {}
    )

    distances = entry.get(
        "distances",
        {}
    )


    # ========================================================
    # VESSEL
    # ========================================================

    source_vessel_id = vessel.get(
        "id"
    )

    vessel_key = vessel_lookup.get(
        str(source_vessel_id)
    )

    if vessel_key is None:

        missing_vessels.add(
            str(source_vessel_id)
        )

        # We don't want to silently invent a VesselKey.
        # This will be handled as a validation failure.
        vessel_key = None


    # ========================================================
    # COUNTRY
    # ========================================================

    flag = vessel.get(
        "flag"
    )

    if flag is None:
        country_key = UNKNOWN_COUNTRY_KEY

    else:

        country_key = country_lookup.get(
            str(flag).upper(),
            UNKNOWN_COUNTRY_KEY
        )

        if (
            str(flag).upper()
            not in country_lookup
        ):

            missing_countries.add(
                str(flag).upper()
            )


    # ========================================================
    # VESSEL TYPE
    # ========================================================

    vessel_type = vessel.get(
        "type"
    )

    if vessel_type is None:

        vessel_type_key = (
            UNKNOWN_VESSEL_TYPE_KEY
        )

    else:

        vessel_type_key = (
            vessel_type_lookup.get(
                str(vessel_type).upper(),
                UNKNOWN_VESSEL_TYPE_KEY
            )
        )

        if (
            str(vessel_type).upper()
            not in vessel_type_lookup
        ):

            missing_vessel_types.add(
                str(vessel_type).upper()
            )


    # ========================================================
    # START / END ANCHORAGES
    # ========================================================

    start_anchorage = port_visit.get(
        "startAnchorage",
        {}
    )

    end_anchorage = port_visit.get(
        "endAnchorage",
        {}
    )


    start_port_id = (
        start_anchorage.get("id")
        if isinstance(
            start_anchorage,
            dict
        )
        else None
    )

    end_port_id = (
        end_anchorage.get("id")
        if isinstance(
            end_anchorage,
            dict
        )
        else None
    )


    # --------------------------------------------------------
    # Start Port Key
    # --------------------------------------------------------

    if start_port_id:

        start_port_key = port_lookup.get(
            str(start_port_id),
            UNKNOWN_PORT_KEY
        )

        if (
            str(start_port_id)
            not in port_lookup
        ):

            missing_start_ports.add(
                str(start_port_id)
            )

    else:

        start_port_key = UNKNOWN_PORT_KEY


    # --------------------------------------------------------
    # End Port Key
    # --------------------------------------------------------

    if end_port_id:

        end_port_key = port_lookup.get(
            str(end_port_id),
            UNKNOWN_PORT_KEY
        )

        if (
            str(end_port_id)
            not in port_lookup
        ):

            missing_end_ports.add(
                str(end_port_id)
            )

    else:

        end_port_key = UNKNOWN_PORT_KEY


    # ========================================================
    # DATE KEY
    # ========================================================

    date_key = None

    if start_timestamp:

        try:

            start_date = (
                pd.to_datetime(
                    start_timestamp,
                    utc=True
                )
                .date()
            )

            date_key = date_lookup.get(
                start_date
            )

            if date_key is None:

                missing_dates.add(
                    str(start_date)
                )

        except Exception:

            missing_dates.add(
                str(start_timestamp)
            )


    # ========================================================
    # PORT VISIT VALUES
    # ========================================================

    visit_id = port_visit.get(
        "visitId"
    )

    confidence = port_visit.get(
        "confidence"
    )

    duration_hours = port_visit.get(
        "durationHrs"
    )


    # ========================================================
    # COORDINATES
    # ========================================================

    latitude = position.get(
        "lat"
    )

    longitude = position.get(
        "lon"
    )


    # ========================================================
    # DOCK INFORMATION
    # ========================================================

    start_at_dock = (
        start_anchorage.get("atDock")
        if isinstance(
            start_anchorage,
            dict
        )
        else None
    )

    end_at_dock = (
        end_anchorage.get("atDock")
        if isinstance(
            end_anchorage,
            dict
        )
        else None
    )


    # ========================================================
    # DISTANCE INFORMATION
    # ========================================================

    start_shore_distance = distances.get(
        "startDistanceFromShoreKm"
    )

    end_shore_distance = distances.get(
        "endDistanceFromShoreKm"
    )

    start_port_distance = distances.get(
        "startDistanceFromPortKm"
    )

    end_port_distance = distances.get(
        "endDistanceFromPortKm"
    )


    # ========================================================
    # APPEND RECORD
    # ========================================================

    records.append(
        {
            "EventID": event_id,
            "EventType": event_type,
            "VisitID": visit_id,
            "DateKey": date_key,
            "VesselKey": vessel_key,
            "CountryKey": country_key,
            "VesselTypeKey": vessel_type_key,
            "StartPortKey": start_port_key,
            "EndPortKey": end_port_key,
            "StartTimestamp": start_timestamp,
            "EndTimestamp": end_timestamp,
            "DurationHours": duration_hours,
            "Latitude": latitude,
            "Longitude": longitude,
            "Confidence": confidence,
            "StartAtDock": start_at_dock,
            "EndAtDock": end_at_dock,
            "StartDistanceFromShoreKm": start_shore_distance,
            "EndDistanceFromShoreKm": end_shore_distance,
            "StartDistanceFromPortKm": start_port_distance,
            "EndDistanceFromPortKm": end_port_distance,
        }
    )


# ============================================================
# CREATE DATAFRAME
# ============================================================

fact_df = pd.DataFrame(
    records
)


print("\n" + "=" * 80)
print("FACT DATA CREATED")
print("=" * 80)

print(
    f"Fact rows : {len(fact_df):,}"
)


# ============================================================
# CREATE SURROGATE FACT KEY
# ============================================================

fact_df.insert(
    0,
    "PortActivityKey",
    range(
        1,
        len(fact_df) + 1
    )
)


# ============================================================
# DATA TYPE CLEANING
# ============================================================

fact_df["EventID"] = (
    fact_df["EventID"]
    .astype(str)
)

fact_df["VisitID"] = (
    fact_df["VisitID"]
    .astype(str)
)

fact_df["DateKey"] = pd.to_numeric(
    fact_df["DateKey"],
    errors="coerce"
)

fact_df["VesselKey"] = pd.to_numeric(
    fact_df["VesselKey"],
    errors="coerce"
)

fact_df["CountryKey"] = pd.to_numeric(
    fact_df["CountryKey"],
    errors="coerce"
)

fact_df["VesselTypeKey"] = pd.to_numeric(
    fact_df["VesselTypeKey"],
    errors="coerce"
)

fact_df["StartPortKey"] = pd.to_numeric(
    fact_df["StartPortKey"],
    errors="coerce"
)

fact_df["EndPortKey"] = pd.to_numeric(
    fact_df["EndPortKey"],
    errors="coerce"
)

fact_df["DurationHours"] = pd.to_numeric(
    fact_df["DurationHours"],
    errors="coerce"
)

fact_df["Latitude"] = pd.to_numeric(
    fact_df["Latitude"],
    errors="coerce"
)

fact_df["Longitude"] = pd.to_numeric(
    fact_df["Longitude"],
    errors="coerce"
)

fact_df["Confidence"] = pd.to_numeric(
    fact_df["Confidence"],
    errors="coerce"
)

fact_df[
    "StartDistanceFromShoreKm"
] = pd.to_numeric(
    fact_df[
        "StartDistanceFromShoreKm"
    ],
    errors="coerce"
)

fact_df[
    "EndDistanceFromShoreKm"
] = pd.to_numeric(
    fact_df[
        "EndDistanceFromShoreKm"
    ],
    errors="coerce"
)

fact_df[
    "StartDistanceFromPortKm"
] = pd.to_numeric(
    fact_df[
        "StartDistanceFromPortKm"
    ],
    errors="coerce"
)

fact_df[
    "EndDistanceFromPortKm"
] = pd.to_numeric(
    fact_df[
        "EndDistanceFromPortKm"
    ],
    errors="coerce"
)


# ============================================================
# TIMESTAMP CONVERSION
# ============================================================

fact_df["StartTimestamp"] = pd.to_datetime(
    fact_df["StartTimestamp"],
    utc=True,
    errors="coerce"
)

fact_df["EndTimestamp"] = pd.to_datetime(
    fact_df["EndTimestamp"],
    utc=True,
    errors="coerce"
)


# ============================================================
# BOOLEAN CLEANING
# ============================================================

fact_df["StartAtDock"] = (
    fact_df["StartAtDock"]
    .astype("boolean")
)

fact_df["EndAtDock"] = (
    fact_df["EndAtDock"]
    .astype("boolean")
)


# ============================================================
# VALIDATION
# ============================================================

print("\n" + "=" * 80)
print("FACT PORT ACTIVITY VALIDATION")
print("=" * 80)


# ------------------------------------------------------------
# Row count
# ------------------------------------------------------------

print(
    f"\nTotal rows : "
    f"{len(fact_df):,}"
)


# ------------------------------------------------------------
# Event IDs
# ------------------------------------------------------------

print(
    f"Event IDs : "
    f"{fact_df['EventID'].nunique():,}"
)

print(
    f"Duplicate Event IDs : "
    f"{fact_df['EventID'].duplicated().sum():,}"
)


# ------------------------------------------------------------
# Visit IDs
# ------------------------------------------------------------

print(
    f"Visit IDs : "
    f"{fact_df['VisitID'].nunique():,}"
)

print(
    f"Duplicate Visit IDs : "
    f"{fact_df['VisitID'].duplicated().sum():,}"
)


# ------------------------------------------------------------
# Missing foreign keys
# ------------------------------------------------------------

print("\nForeign-key validation:")

print(
    f"Missing VesselKey      : "
    f"{fact_df['VesselKey'].isna().sum():,}"
)

print(
    f"Missing CountryKey     : "
    f"{fact_df['CountryKey'].isna().sum():,}"
)

print(
    f"Missing VesselTypeKey  : "
    f"{fact_df['VesselTypeKey'].isna().sum():,}"
)

print(
    f"Missing StartPortKey   : "
    f"{fact_df['StartPortKey'].isna().sum():,}"
)

print(
    f"Missing EndPortKey     : "
    f"{fact_df['EndPortKey'].isna().sum():,}"
)

print(
    f"Missing DateKey        : "
    f"{fact_df['DateKey'].isna().sum():,}"
)


# ------------------------------------------------------------
# Timestamp validation
# ------------------------------------------------------------

print("\nTimestamp validation:")

print(
    f"Missing StartTimestamp : "
    f"{fact_df['StartTimestamp'].isna().sum():,}"
)

print(
    f"Missing EndTimestamp   : "
    f"{fact_df['EndTimestamp'].isna().sum():,}"
)

invalid_intervals = (
    fact_df["StartTimestamp"]
    >
    fact_df["EndTimestamp"]
).sum()

print(
    f"Start > End            : "
    f"{invalid_intervals:,}"
)


# ------------------------------------------------------------
# Coordinate validation
# ------------------------------------------------------------

invalid_lat = (
    (fact_df["Latitude"] < -90)
    |
    (fact_df["Latitude"] > 90)
).sum()

invalid_lon = (
    (fact_df["Longitude"] < -180)
    |
    (fact_df["Longitude"] > 180)
).sum()

print("\nGeographic validation:")

print(
    f"Missing Latitude       : "
    f"{fact_df['Latitude'].isna().sum():,}"
)

print(
    f"Missing Longitude      : "
    f"{fact_df['Longitude'].isna().sum():,}"
)

print(
    f"Invalid Latitude       : "
    f"{invalid_lat:,}"
)

print(
    f"Invalid Longitude      : "
    f"{invalid_lon:,}"
)


# ============================================================
# LOOKUP WARNING SUMMARY
# ============================================================

print("\n" + "-" * 80)
print("LOOKUP SUMMARY")
print("-" * 80)

print(
    f"Unmatched vessels      : "
    f"{len(missing_vessels):,}"
)

print(
    f"Unmatched countries    : "
    f"{len(missing_countries):,}"
)

print(
    f"Unmatched vessel types : "
    f"{len(missing_vessel_types):,}"
)

print(
    f"Unmatched start ports  : "
    f"{len(missing_start_ports):,}"
)

print(
    f"Unmatched end ports    : "
    f"{len(missing_end_ports):,}"
)

print(
    f"Unmatched dates        : "
    f"{len(missing_dates):,}"
)


# ============================================================
# STOP ON CRITICAL FK FAILURES
# ============================================================

critical_failures = (
    len(missing_vessels)
    +
    fact_df["DateKey"].isna().sum()
)

if critical_failures > 0:

    print("\n" + "=" * 80)

    print(
        "ERROR: Critical foreign-key "
        "mapping failures detected."
    )

    print(
        "The fact table will NOT be saved."
    )

    print("=" * 80)

    raise ValueError(
        "Critical dimension mapping failure."
    )


# ============================================================
# FINAL COLUMN ORDER
# ============================================================

fact_df = fact_df[
    [
        "PortActivityKey",
        "EventID",
        "VisitID",
        "DateKey",
        "VesselKey",
        "CountryKey",
        "VesselTypeKey",
        "StartPortKey",
        "EndPortKey",
        "StartTimestamp",
        "EndTimestamp",
        "DurationHours",
        "Latitude",
        "Longitude",
        "Confidence",
        "StartAtDock",
        "EndAtDock",
        "StartDistanceFromShoreKm",
        "EndDistanceFromShoreKm",
        "StartDistanceFromPortKm",
        "EndDistanceFromPortKm",
    ]
]


# ============================================================
# SAVE
# ============================================================

fact_df.to_csv(
    OUTPUT_FILE,
    index=False,
    encoding="utf-8"
)


print("\n" + "=" * 80)
print("FACT PORT ACTIVITY SAVED")
print("=" * 80)

print(
    f"Output:\n{OUTPUT_FILE}"
)

print(
    f"\nRows saved : "
    f"{len(fact_df):,}"
)

print("=" * 80)