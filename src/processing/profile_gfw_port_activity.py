import json
from pathlib import Path

import pandas as pd


# ============================================================
# CONFIGURATION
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

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "gfw"
    / "port_activity"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

PROFILE_CSV = OUTPUT_DIR / "port_activity_profile.csv"


# ============================================================
# ANALYSIS DATE RANGE
# ============================================================

ANALYSIS_START = pd.Timestamp("2022-01-01", tz="UTC")
ANALYSIS_END = pd.Timestamp("2026-01-01", tz="UTC")


# ============================================================
# LOAD DATA
# ============================================================

print("=" * 80)
print("GFW PORT ACTIVITY — STAGE B DATA PROFILING")
print("=" * 80)

print()
print(f"Project root : {PROJECT_ROOT}")
print(f"Input file   : {INPUT_FILE}")
print()

if not INPUT_FILE.exists():
    raise FileNotFoundError(
        f"Port activity file not found:\n{INPUT_FILE}"
    )

with open(INPUT_FILE, "r", encoding="utf-8") as f:
    data = json.load(f)


# ============================================================
# HANDLE RESPONSE FORMAT
# ============================================================

if isinstance(data, dict):
    records = data.get("entries", [])

elif isinstance(data, list):
    records = data

else:
    raise RuntimeError(
        f"Unexpected JSON structure: {type(data)}"
    )


print(f"Records loaded: {len(records):,}")

if not records:
    raise RuntimeError("No port activity records found.")


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def get_nested(record, *keys):
    """
    Safely retrieve nested dictionary values.
    """
    value = record

    for key in keys:
        if not isinstance(value, dict):
            return None

        value = value.get(key)

    return value


def timestamp(value):
    """
    Convert timestamp to UTC pandas Timestamp.
    """
    if value is None:
        return pd.NaT

    try:
        return pd.to_datetime(value, utc=True)
    except Exception:
        return pd.NaT


def unique_count(values):
    """
    Count unique non-null values.
    """
    cleaned = [
        str(v)
        for v in values
        if v is not None
        and str(v).strip() != ""
        and str(v).lower() != "nan"
    ]

    return len(set(cleaned))


# ============================================================
# BUILD FLAT PROFILING TABLE
# ============================================================

rows = []

for record in records:

    start = timestamp(record.get("start"))
    end = timestamp(record.get("end"))

    vessel = record.get("vessel") or {}
    port_visit = record.get("port_visit") or {}
    position = record.get("position") or {}
    distances = record.get("distances") or {}

    start_anchorage = port_visit.get("startAnchorage") or {}
    intermediate_anchorage = (
        port_visit.get("intermediateAnchorage") or {}
    )
    end_anchorage = port_visit.get("endAnchorage") or {}

    rows.append(
        {
            "event_id": record.get("id"),
            "event_type": record.get("type"),

            "start": start,
            "end": end,

            "latitude": position.get("lat"),
            "longitude": position.get("lon"),

            "vessel_id": vessel.get("id"),
            "vessel_name": vessel.get("name"),
            "ssvid": vessel.get("ssvid"),
            "flag": vessel.get("flag"),
            "vessel_type": vessel.get("type"),

            "visit_id": port_visit.get("visitId"),
            "confidence": port_visit.get("confidence"),
            "duration_hrs": port_visit.get("durationHrs"),

            "start_anchorage_id":
                start_anchorage.get("anchorageId"),

            "start_port_id":
                start_anchorage.get("id"),

            "start_port_name":
                start_anchorage.get("name"),

            "start_port_flag":
                start_anchorage.get("flag"),

            "start_at_dock":
                start_anchorage.get("atDock"),

            "intermediate_anchorage_id":
                intermediate_anchorage.get("anchorageId"),

            "intermediate_port_id":
                intermediate_anchorage.get("id"),

            "intermediate_port_name":
                intermediate_anchorage.get("name"),

            "end_anchorage_id":
                end_anchorage.get("anchorageId"),

            "end_port_id":
                end_anchorage.get("id"),

            "end_port_name":
                end_anchorage.get("name"),

            "end_port_flag":
                end_anchorage.get("flag"),

            "end_at_dock":
                end_anchorage.get("atDock"),

            "start_distance_from_shore_km":
                distances.get("startDistanceFromShoreKm"),

            "end_distance_from_shore_km":
                distances.get("endDistanceFromShoreKm"),

            "start_distance_from_port_km":
                distances.get("startDistanceFromPortKm"),

            "end_distance_from_port_km":
                distances.get("endDistanceFromPortKm"),
        }
    )


df = pd.DataFrame(rows)


# ============================================================
# BASIC INFORMATION
# ============================================================

print()
print("=" * 80)
print("1. BASIC DATASET INFORMATION")
print("=" * 80)

print(f"Total records       : {len(df):,}")
print(
    f"Unique event IDs    : "
    f"{df['event_id'].nunique(dropna=True):,}"
)
print(
    f"Unique visit IDs    : "
    f"{df['visit_id'].nunique(dropna=True):,}"
)
print(
    f"Unique vessels      : "
    f"{df['vessel_id'].nunique(dropna=True):,}"
)
print(
    f"Unique SSVIDs       : "
    f"{df['ssvid'].nunique(dropna=True):,}"
)


# ============================================================
# EVENT TYPE
# ============================================================

print()
print("=" * 80)
print("2. EVENT TYPE")
print("=" * 80)

print(df["event_type"].value_counts(dropna=False).to_string())


# ============================================================
# DATE ANALYSIS
# ============================================================

print()
print("=" * 80)
print("3. DATE ANALYSIS")
print("=" * 80)

print(f"Requested analysis start : {ANALYSIS_START}")
print(f"Requested analysis end   : {ANALYSIS_END}")

print()
print(f"Earliest event start : {df['start'].min()}")
print(f"Latest event start   : {df['start'].max()}")
print(f"Earliest event end   : {df['end'].min()}")
print(f"Latest event end     : {df['end'].max()}")

missing_start = df["start"].isna().sum()
missing_end = df["end"].isna().sum()

print()
print(f"Missing start dates : {missing_start:,}")
print(f"Missing end dates   : {missing_end:,}")


# ============================================================
# DATE OVERLAP LOGIC
# ============================================================

valid_dates = (
    df["start"].notna()
    & df["end"].notna()
)

overlap = (
    valid_dates
    & (df["start"] < ANALYSIS_END)
    & (df["end"] >= ANALYSIS_START)
)

starts_before = (
    valid_dates
    & (df["start"] < ANALYSIS_START)
)

ends_after = (
    valid_dates
    & (df["end"] >= ANALYSIS_END)
)

fully_inside = (
    valid_dates
    & (df["start"] >= ANALYSIS_START)
    & (df["end"] < ANALYSIS_END)
)

outside_before = (
    valid_dates
    & (df["end"] < ANALYSIS_START)
)

outside_after = (
    valid_dates
    & (df["start"] >= ANALYSIS_END)
)

print()
print("DATE WINDOW CLASSIFICATION")
print("-" * 80)

print(
    f"Overlaps 2022–2025        : "
    f"{overlap.sum():,}"
)

print(
    f"Starts before 2022        : "
    f"{starts_before.sum():,}"
)

print(
    f"Ends on/after 2026        : "
    f"{ends_after.sum():,}"
)

print(
    f"Fully inside 2022–2025    : "
    f"{fully_inside.sum():,}"
)

print(
    f"Completely before 2022    : "
    f"{outside_before.sum():,}"
)

print(
    f"Starts on/after 2026      : "
    f"{outside_after.sum():,}"
)


# ============================================================
# DURATION ANALYSIS
# ============================================================

print()
print("=" * 80)
print("4. PORT VISIT DURATION")
print("=" * 80)

df["calculated_duration_hrs"] = (
    df["end"] - df["start"]
).dt.total_seconds() / 3600

print(
    df[
        [
            "duration_hrs",
            "calculated_duration_hrs"
        ]
    ].describe()
)


# ============================================================
# DURATION QUALITY
# ============================================================

duration_valid = (
    df["duration_hrs"].notna()
    & df["calculated_duration_hrs"].notna()
)

duration_difference = (
    df.loc[duration_valid, "duration_hrs"]
    - df.loc[duration_valid, "calculated_duration_hrs"]
).abs()

print()
print(
    f"Duration values available : "
    f"{df['duration_hrs'].notna().sum():,}"
)

print(
    f"Calculated durations      : "
    f"{df['calculated_duration_hrs'].notna().sum():,}"
)

if len(duration_difference) > 0:
    print(
        f"Mean duration difference  : "
        f"{duration_difference.mean():.4f} hrs"
    )

    print(
        f"Maximum difference        : "
        f"{duration_difference.max():.4f} hrs"
    )


# ============================================================
# VESSEL ANALYSIS
# ============================================================

print()
print("=" * 80)
print("5. VESSEL ANALYSIS")
print("=" * 80)

print(
    f"Unique vessels : "
    f"{df['vessel_id'].nunique(dropna=True):,}"
)

print()
print("Top vessel types:")
print(
    df["vessel_type"]
    .value_counts(dropna=False)
    .head(20)
    .to_string()
)

print()
print("Top flags:")
print(
    df["flag"]
    .value_counts(dropna=False)
    .head(20)
    .to_string()
)


# ============================================================
# PORT ANALYSIS
# ============================================================

print()
print("=" * 80)
print("6. PORT ANALYSIS")
print("=" * 80)

all_port_ids = pd.concat(
    [
        df["start_port_id"],
        df["intermediate_port_id"],
        df["end_port_id"],
    ],
    ignore_index=True,
)

all_port_names = pd.concat(
    [
        df["start_port_name"],
        df["intermediate_port_name"],
        df["end_port_name"],
    ],
    ignore_index=True,
)

print(
    f"Unique port IDs   : "
    f"{all_port_ids.nunique(dropna=True):,}"
)

print(
    f"Unique port names : "
    f"{all_port_names.nunique(dropna=True):,}"
)

print()
print("Top start ports:")
print(
    df["start_port_name"]
    .value_counts(dropna=False)
    .head(20)
    .to_string()
)

print()
print("Top end ports:")
print(
    df["end_port_name"]
    .value_counts(dropna=False)
    .head(20)
    .to_string()
)


# ============================================================
# ANCHORAGE ANALYSIS
# ============================================================

print()
print("=" * 80)
print("7. ANCHORAGE ANALYSIS")
print("=" * 80)

print(
    f"Start anchorage IDs       : "
    f"{df['start_anchorage_id'].nunique(dropna=True):,}"
)

print(
    f"Intermediate anchorage IDs: "
    f"{df['intermediate_anchorage_id'].nunique(dropna=True):,}"
)

print(
    f"End anchorage IDs         : "
    f"{df['end_anchorage_id'].nunique(dropna=True):,}"
)

print()
print("Start at dock:")
print(
    df["start_at_dock"]
    .value_counts(dropna=False)
    .to_string()
)

print()
print("End at dock:")
print(
    df["end_at_dock"]
    .value_counts(dropna=False)
    .to_string()
)


# ============================================================
# CONFIDENCE
# ============================================================

print()
print("=" * 80)
print("8. CONFIDENCE")
print("=" * 80)

print(
    df["confidence"]
    .value_counts(dropna=False)
    .sort_index()
    .to_string()
)


# ============================================================
# GEOGRAPHIC ANALYSIS
# ============================================================

print()
print("=" * 80)
print("9. GEOGRAPHIC COVERAGE")
print("=" * 80)

print(
    f"Latitude min  : {df['latitude'].min()}"
)

print(
    f"Latitude max  : {df['latitude'].max()}"
)

print(
    f"Longitude min : {df['longitude'].min()}"
)

print(
    f"Longitude max : {df['longitude'].max()}"
)

print()
print(
    f"Missing latitude  : "
    f"{df['latitude'].isna().sum():,}"
)

print(
    f"Missing longitude : "
    f"{df['longitude'].isna().sum():,}"
)

invalid_coordinates = (
    df["latitude"].notna()
    & df["longitude"].notna()
    & (
        (df["latitude"] < -90)
        | (df["latitude"] > 90)
        | (df["longitude"] < -180)
        | (df["longitude"] > 180)
    )
)

print(
    f"Invalid coordinates : "
    f"{invalid_coordinates.sum():,}"
)


# ============================================================
# REGION ANALYSIS
# ============================================================

print()
print("=" * 80)
print("10. REGION INFORMATION")
print("=" * 80)

region_counts = {
    "mpa": 0,
    "eez": 0,
    "rfmo": 0,
    "fao": 0,
    "majorFao": 0,
    "eez12Nm": 0,
    "highSeas": 0,
}

for record in records:

    regions = record.get("regions") or {}

    for key in region_counts:

        value = regions.get(key)

        if value:
            region_counts[key] += 1

for key, count in region_counts.items():

    print(
        f"{key:15s}: "
        f"{count:,} records"
    )


# ============================================================
# DISTANCE ANALYSIS
# ============================================================

print()
print("=" * 80)
print("11. DISTANCE INFORMATION")
print("=" * 80)

distance_columns = [
    "start_distance_from_shore_km",
    "end_distance_from_shore_km",
    "start_distance_from_port_km",
    "end_distance_from_port_km",
]

print(
    df[distance_columns].describe().to_string()
)


# ============================================================
# MISSING VALUE ANALYSIS
# ============================================================

print()
print("=" * 80)
print("12. MISSING VALUES")
print("=" * 80)

missing = (
    df.isna()
    .sum()
    .sort_values(ascending=False)
)

missing_percentage = (
    missing / len(df) * 100
)

missing_table = pd.DataFrame(
    {
        "missing_count": missing,
        "missing_percentage": missing_percentage.round(2),
    }
)

print(
    missing_table
    .to_string()
)


# ============================================================
# DUPLICATE CHECKS
# ============================================================

print()
print("=" * 80)
print("13. DUPLICATE CHECKS")
print("=" * 80)

print(
    f"Duplicate event IDs : "
    f"{df['event_id'].duplicated().sum():,}"
)

print(
    f"Duplicate visit IDs : "
    f"{df['visit_id'].duplicated().sum():,}"
)

print(
    f"Duplicate full rows : "
    f"{df.duplicated().sum():,}"
)


# ============================================================
# PORT ACTIVITY FACT CANDIDATE COLUMNS
# ============================================================

print()
print("=" * 80)
print("14. FACTPORTACTIVITY CANDIDATE COLUMNS")
print("=" * 80)

candidate_columns = [
    "event_id",
    "visit_id",
    "start",
    "end",
    "duration_hrs",
    "vessel_id",
    "ssvid",
    "vessel_name",
    "flag",
    "vessel_type",
    "start_port_id",
    "start_port_name",
    "start_port_flag",
    "start_anchorage_id",
    "start_at_dock",
    "intermediate_port_id",
    "intermediate_port_name",
    "intermediate_anchorage_id",
    "end_port_id",
    "end_port_name",
    "end_port_flag",
    "end_anchorage_id",
    "end_at_dock",
    "latitude",
    "longitude",
    "confidence",
    "start_distance_from_shore_km",
    "end_distance_from_shore_km",
    "start_distance_from_port_km",
    "end_distance_from_port_km",
]

for i, column in enumerate(candidate_columns, start=1):

    print(f"{i:02d}. {column}")


# ============================================================
# SAVE PROFILE TABLE
# ============================================================

df.to_csv(
    PROFILE_CSV,
    index=False
)

print()
print("=" * 80)
print("PROFILE COMPLETE")
print("=" * 80)

print()
print(
    f"Profile output saved to:\n{PROFILE_CSV}"
)

print()
print("Next step:")
print(
    "Use these profiling results to design the final "
    "FactPortActivity grain and columns."
)

print("=" * 80)