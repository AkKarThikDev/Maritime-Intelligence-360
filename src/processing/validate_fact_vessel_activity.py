import os
import json
import hashlib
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
    "fact_vessel_activity.csv"
)

OUTPUT_DIR = os.path.dirname(FACT_FILE)

REPORT_FILE = os.path.join(
    OUTPUT_DIR,
    "fact_vessel_activity_validation_report.txt"
)

JSON_REPORT_FILE = os.path.join(
    OUTPUT_DIR,
    "fact_vessel_activity_validation_report.json"
)

CHUNK_SIZE = 200_000


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def find_column(columns, candidates):
    """
    Find a column using case-insensitive matching.
    """
    lookup = {str(c).lower(): c for c in columns}

    for candidate in candidates:
        if candidate.lower() in lookup:
            return lookup[candidate.lower()]

    return None


def safe_numeric(series):
    return pd.to_numeric(series, errors="coerce")


# ============================================================
# START
# ============================================================

print("=" * 70)
print("FACT VESSEL ACTIVITY - VALIDATION")
print("=" * 70)

if not os.path.exists(FACT_FILE):
    raise FileNotFoundError(
        f"Fact file not found:\n{FACT_FILE}"
    )

file_size_gb = os.path.getsize(FACT_FILE) / (1024 ** 3)

print(f"\nFile:")
print(FACT_FILE)

print(f"\nFile size: {file_size_gb:.2f} GB")


# ============================================================
# READ HEADER
# ============================================================

print("\nReading file structure...")

sample = pd.read_csv(
    FACT_FILE,
    nrows=5,
    low_memory=False
)

columns = list(sample.columns)

print("\nColumns:")
for i, column in enumerate(columns, start=1):
    print(f"{i:02d}. {column}")


# ============================================================
# IDENTIFY IMPORTANT COLUMNS
# ============================================================

vessel_col = find_column(
    columns,
    [
        "vesselId",
        "vessel_id",
        "vesselID"
    ]
)

mmsi_col = find_column(
    columns,
    [
        "mmsi",
        "ssvid"
    ]
)

vessel_type_col = find_column(
    columns,
    [
        "vesselType",
        "vessel_type",
        "shipType",
        "ship_type"
    ]
)

gear_col = find_column(
    columns,
    [
        "gearType",
        "gear_type",
        "geartype"
    ]
)

flag_col = find_column(
    columns,
    [
        "flag",
        "flagName"
    ]
)

lat_col = find_column(
    columns,
    [
        "lat",
        "latitude"
    ]
)

lon_col = find_column(
    columns,
    [
        "lon",
        "longitude"
    ]
)

hours_col = find_column(
    columns,
    [
        "hours",
        "hoursPresent",
        "hours_present"
    ]
)

date_col = find_column(
    columns,
    [
        "date",
        "Date"
    ]
)

entry_col = find_column(
    columns,
    [
        "entryTimestamp",
        "entry_timestamp"
    ]
)

exit_col = find_column(
    columns,
    [
        "exitTimestamp",
        "exit_timestamp"
    ]
)


print("\nDetected important columns:")

detected = {
    "Vessel": vessel_col,
    "MMSI/SSVID": mmsi_col,
    "Vessel Type": vessel_type_col,
    "Gear Type": gear_col,
    "Flag": flag_col,
    "Latitude": lat_col,
    "Longitude": lon_col,
    "Hours": hours_col,
    "Date": date_col,
    "Entry Timestamp": entry_col,
    "Exit Timestamp": exit_col,
}

for name, column in detected.items():
    print(f"{name:20} -> {column}")


# ============================================================
# VALIDATION VARIABLES
# ============================================================

total_rows = 0

null_counts = {column: 0 for column in columns}

numeric_stats = {
    "lat_min": np.inf,
    "lat_max": -np.inf,
    "lon_min": np.inf,
    "lon_max": -np.inf,
    "hours_min": np.inf,
    "hours_max": -np.inf,
    "hours_sum": 0.0,
    "hours_count": 0,
    "invalid_latitude": 0,
    "invalid_longitude": 0,
    "zero_coordinates": 0,
    "zero_hours": 0,
    "negative_hours": 0,
}

unique_vessels = set()
unique_mmsi = set()
unique_vessel_types = set()
unique_gears = set()
unique_flags = set()

vessel_type_counts = {}
gear_counts = {}
flag_counts = {}

date_min = None
date_max = None

entry_min = None
entry_max = None
exit_min = None
exit_max = None

entry_after_exit = 0

within_chunk_duplicates = 0

# ------------------------------------------------------------
# Hash file for global duplicate screening
# ------------------------------------------------------------

hash_file = os.path.join(
    OUTPUT_DIR,
    "_fact_activity_row_hashes.bin"
)

if os.path.exists(hash_file):
    os.remove(hash_file)


# ============================================================
# PROCESS IN CHUNKS
# ============================================================

print("\n" + "=" * 70)
print("PROCESSING 16 MILLION ROWS")
print("=" * 70)

chunk_number = 0

with open(hash_file, "ab") as hash_output:

    for chunk in pd.read_csv(
        FACT_FILE,
        chunksize=CHUNK_SIZE,
        low_memory=False
    ):

        chunk_number += 1
        rows = len(chunk)

        total_rows += rows

        print(
            f"Chunk {chunk_number:03d} | "
            f"Rows: {rows:,} | "
            f"Total: {total_rows:,}"
        )

        # ----------------------------------------------------
        # NULL COUNTS
        # ----------------------------------------------------

        nulls = chunk.isna().sum()

        for column in columns:
            null_counts[column] += int(nulls[column])

        # ----------------------------------------------------
        # WITHIN-CHUNK DUPLICATES
        # ----------------------------------------------------

        within_chunk_duplicates += int(
            chunk.duplicated().sum()
        )

        # ----------------------------------------------------
        # GLOBAL HASHES
        # ----------------------------------------------------

        row_hashes = pd.util.hash_pandas_object(
            chunk,
            index=False
        ).to_numpy(dtype=np.uint64)

        row_hashes.tofile(hash_output)

        # ----------------------------------------------------
        # UNIQUE VALUES
        # ----------------------------------------------------

        if vessel_col:
            values = chunk[vessel_col].dropna().astype(str)
            unique_vessels.update(values)

        if mmsi_col:
            values = chunk[mmsi_col].dropna().astype(str)
            unique_mmsi.update(values)

        if vessel_type_col:
            values = chunk[vessel_type_col].dropna().astype(str)

            unique_vessel_types.update(values)

            counts = values.value_counts()

            for key, value in counts.items():
                vessel_type_counts[key] = (
                    vessel_type_counts.get(key, 0) + int(value)
                )

        if gear_col:
            values = chunk[gear_col].dropna().astype(str)

            unique_gears.update(values)

            counts = values.value_counts()

            for key, value in counts.items():
                gear_counts[key] = (
                    gear_counts.get(key, 0) + int(value)
                )

        if flag_col:
            values = chunk[flag_col].dropna().astype(str)

            unique_flags.update(values)

            counts = values.value_counts()

            for key, value in counts.items():
                flag_counts[key] = (
                    flag_counts.get(key, 0) + int(value)
                )

        # ----------------------------------------------------
        # LATITUDE
        # ----------------------------------------------------

        if lat_col:

            lat = safe_numeric(chunk[lat_col])

            if len(lat.dropna()) > 0:

                numeric_stats["lat_min"] = min(
                    numeric_stats["lat_min"],
                    lat.min()
                )

                numeric_stats["lat_max"] = max(
                    numeric_stats["lat_max"],
                    lat.max()
                )

                numeric_stats["invalid_latitude"] += int(
                    ((lat < -90) | (lat > 90)).sum()
                )

        # ----------------------------------------------------
        # LONGITUDE
        # ----------------------------------------------------

        if lon_col:

            lon = safe_numeric(chunk[lon_col])

            if len(lon.dropna()) > 0:

                numeric_stats["lon_min"] = min(
                    numeric_stats["lon_min"],
                    lon.min()
                )

                numeric_stats["lon_max"] = max(
                    numeric_stats["lon_max"],
                    lon.max()
                )

                numeric_stats["invalid_longitude"] += int(
                    ((lon < -180) | (lon > 180)).sum()
                )

        # ----------------------------------------------------
        # (0,0) COORDINATES
        # ----------------------------------------------------

        if lat_col and lon_col:

            lat = safe_numeric(chunk[lat_col])
            lon = safe_numeric(chunk[lon_col])

            numeric_stats["zero_coordinates"] += int(
                ((lat == 0) & (lon == 0)).sum()
            )

        # ----------------------------------------------------
        # HOURS
        # ----------------------------------------------------

        if hours_col:

            hours = safe_numeric(chunk[hours_col])

            valid_hours = hours.dropna()

            if len(valid_hours) > 0:

                numeric_stats["hours_min"] = min(
                    numeric_stats["hours_min"],
                    valid_hours.min()
                )

                numeric_stats["hours_max"] = max(
                    numeric_stats["hours_max"],
                    valid_hours.max()
                )

                numeric_stats["hours_sum"] += float(
                    valid_hours.sum()
                )

                numeric_stats["hours_count"] += len(
                    valid_hours
                )

                numeric_stats["zero_hours"] += int(
                    (hours == 0).sum()
                )

                numeric_stats["negative_hours"] += int(
                    (hours < 0).sum()
                )

        # ----------------------------------------------------
        # DATE
        # ----------------------------------------------------

        if date_col:

            dates = pd.to_datetime(
                chunk[date_col],
                errors="coerce"
            )

            valid_dates = dates.dropna()

            if len(valid_dates) > 0:

                current_min = valid_dates.min()
                current_max = valid_dates.max()

                if date_min is None or current_min < date_min:
                    date_min = current_min

                if date_max is None or current_max > date_max:
                    date_max = current_max

        # ----------------------------------------------------
        # ENTRY / EXIT TIMESTAMPS
        # ----------------------------------------------------

        if entry_col:

            entry = pd.to_datetime(
                chunk[entry_col],
                errors="coerce"
            )

            valid_entry = entry.dropna()

            if len(valid_entry) > 0:

                current_min = valid_entry.min()
                current_max = valid_entry.max()

                if entry_min is None or current_min < entry_min:
                    entry_min = current_min

                if entry_max is None or current_max > entry_max:
                    entry_max = current_max

        else:
            entry = None

        if exit_col:

            exit_time = pd.to_datetime(
                chunk[exit_col],
                errors="coerce"
            )

            valid_exit = exit_time.dropna()

            if len(valid_exit) > 0:

                current_min = valid_exit.min()
                current_max = valid_exit.max()

                if exit_min is None or current_min < exit_min:
                    exit_min = current_min

                if exit_max is None or current_max > exit_max:
                    exit_max = current_max

        else:
            exit_time = None

        # ----------------------------------------------------
        # ENTRY AFTER EXIT
        # ----------------------------------------------------

        if entry is not None and exit_time is not None:

            valid_pair = entry.notna() & exit_time.notna()

            entry_after_exit += int(
                (
                    entry[valid_pair]
                    > exit_time[valid_pair]
                ).sum()
            )


# ============================================================
# GLOBAL DUPLICATE HASH CHECK
# ============================================================

print("\n" + "=" * 70)
print("GLOBAL DUPLICATE CHECK")
print("=" * 70)

print("Loading row hashes for duplicate screening...")

hash_array = np.memmap(
    hash_file,
    dtype=np.uint64,
    mode="r",
    shape=(total_rows,)
)

sorted_hashes = np.sort(hash_array)

global_duplicate_count = int(
    np.sum(sorted_hashes[1:] == sorted_hashes[:-1])
)

del sorted_hashes
del hash_array

try:
    os.remove(hash_file)
except PermissionError:
    pass


# ============================================================
# CALCULATE FINAL METRICS
# ============================================================

if numeric_stats["hours_count"] > 0:

    hours_mean = (
        numeric_stats["hours_sum"]
        / numeric_stats["hours_count"]
    )

else:
    hours_mean = None


if numeric_stats["lat_min"] == np.inf:
    numeric_stats["lat_min"] = None
    numeric_stats["lat_max"] = None

if numeric_stats["lon_min"] == np.inf:
    numeric_stats["lon_min"] = None
    numeric_stats["lon_max"] = None

if numeric_stats["hours_min"] == np.inf:
    numeric_stats["hours_min"] = None
    numeric_stats["hours_max"] = None


# ============================================================
# VALIDATION STATUS
# ============================================================

checks = {}

checks["row_count"] = (
    total_rows == 16_000_000
)

checks["duplicate_rows"] = (
    global_duplicate_count == 0
)

checks["invalid_latitude"] = (
    numeric_stats["invalid_latitude"] == 0
)

checks["invalid_longitude"] = (
    numeric_stats["invalid_longitude"] == 0
)

checks["zero_coordinates"] = (
    numeric_stats["zero_coordinates"] == 0
)

checks["zero_hours"] = (
    numeric_stats["zero_hours"] == 0
)

checks["negative_hours"] = (
    numeric_stats["negative_hours"] == 0
)

checks["entry_after_exit"] = (
    entry_after_exit == 0
)


# ============================================================
# PRINT SUMMARY
# ============================================================

print("\n" + "=" * 70)
print("VALIDATION SUMMARY")
print("=" * 70)

print(f"\nTotal rows              : {total_rows:,}")
print(f"Expected rows           : 16,000,000")

print(
    f"\nGlobal duplicate rows   : "
    f"{global_duplicate_count:,}"
)

print(
    f"Within-chunk duplicates : "
    f"{within_chunk_duplicates:,}"
)

print(
    f"\nUnique vessels          : "
    f"{len(unique_vessels):,}"
)

print(
    f"Unique MMSI/SSVID       : "
    f"{len(unique_mmsi):,}"
)

print(
    f"Unique vessel types     : "
    f"{len(unique_vessel_types):,}"
)

print(
    f"Unique gear types       : "
    f"{len(unique_gears):,}"
)

print(
    f"Unique flags            : "
    f"{len(unique_flags):,}"
)


# ============================================================
# DATE / TIMESTAMP SUMMARY
# ============================================================

print("\nDATE RANGE")

print(f"Date minimum            : {date_min}")
print(f"Date maximum            : {date_max}")

print("\nENTRY TIMESTAMP")

print(f"Minimum                 : {entry_min}")
print(f"Maximum                 : {entry_max}")

print("\nEXIT TIMESTAMP")

print(f"Minimum                 : {exit_min}")
print(f"Maximum                 : {exit_max}")

print(
    f"\nEntry after exit        : "
    f"{entry_after_exit:,}"
)


# ============================================================
# GEO SUMMARY
# ============================================================

print("\nGEOGRAPHIC VALIDATION")

print(
    f"Latitude minimum        : "
    f"{numeric_stats['lat_min']}"
)

print(
    f"Latitude maximum        : "
    f"{numeric_stats['lat_max']}"
)

print(
    f"Invalid latitude        : "
    f"{numeric_stats['invalid_latitude']:,}"
)

print(
    f"Longitude minimum       : "
    f"{numeric_stats['lon_min']}"
)

print(
    f"Longitude maximum       : "
    f"{numeric_stats['lon_max']}"
)

print(
    f"Invalid longitude       : "
    f"{numeric_stats['invalid_longitude']:,}"
)

print(
    f"(0,0) coordinates       : "
    f"{numeric_stats['zero_coordinates']:,}"
)


# ============================================================
# HOURS SUMMARY
# ============================================================

print("\nHOURS VALIDATION")

print(
    f"Minimum hours           : "
    f"{numeric_stats['hours_min']}"
)

print(
    f"Maximum hours           : "
    f"{numeric_stats['hours_max']}"
)

print(
    f"Mean hours              : "
    f"{hours_mean}"
)

print(
    f"Zero hours              : "
    f"{numeric_stats['zero_hours']:,}"
)

print(
    f"Negative hours          : "
    f"{numeric_stats['negative_hours']:,}"
)


# ============================================================
# NULL SUMMARY
# ============================================================

print("\nNULL VALUES")

for column in columns:

    count = null_counts[column]

    percentage = (
        count / total_rows * 100
        if total_rows > 0
        else 0
    )

    print(
        f"{column:30} "
        f"{count:12,} "
        f"({percentage:.4f}%)"
    )


# ============================================================
# VALUE DISTRIBUTIONS
# ============================================================

print("\nVESSEL TYPE DISTRIBUTION")

for key, value in sorted(
    vessel_type_counts.items(),
    key=lambda x: x[1],
    reverse=True
):

    print(
        f"{str(key):30} {value:,}"
    )


print("\nGEAR TYPE DISTRIBUTION")

for key, value in sorted(
    gear_counts.items(),
    key=lambda x: x[1],
    reverse=True
):

    print(
        f"{str(key):30} {value:,}"
    )


print("\nFLAG DISTRIBUTION")

for key, value in sorted(
    flag_counts.items(),
    key=lambda x: x[1],
    reverse=True
):

    print(
        f"{str(key):30} {value:,}"
    )


# ============================================================
# FINAL STATUS
# ============================================================

all_passed = all(checks.values())

print("\n" + "=" * 70)

if all_passed:
    print("STATUS: PASS")
    print("FactVesselActivity is ready for the MySQL loading stage.")
else:
    print("STATUS: REVIEW REQUIRED")
    print("One or more validation checks failed.")

print("=" * 70)


# ============================================================
# SAVE REPORT
# ============================================================

report = {
    "file": FACT_FILE,
    "file_size_gb": round(file_size_gb, 3),

    "total_rows": total_rows,
    "expected_rows": 16_000_000,

    "global_duplicate_rows": global_duplicate_count,
    "within_chunk_duplicates": within_chunk_duplicates,

    "unique_vessels": len(unique_vessels),
    "unique_mmsi_ssvid": len(unique_mmsi),
    "unique_vessel_types": len(unique_vessel_types),
    "unique_gear_types": len(unique_gears),
    "unique_flags": len(unique_flags),

    "date_min": str(date_min),
    "date_max": str(date_max),

    "entry_min": str(entry_min),
    "entry_max": str(entry_max),

    "exit_min": str(exit_min),
    "exit_max": str(exit_max),

    "entry_after_exit": entry_after_exit,

    "latitude_min": numeric_stats["lat_min"],
    "latitude_max": numeric_stats["lat_max"],
    "invalid_latitude": numeric_stats["invalid_latitude"],

    "longitude_min": numeric_stats["lon_min"],
    "longitude_max": numeric_stats["lon_max"],
    "invalid_longitude": numeric_stats["invalid_longitude"],

    "zero_coordinates": numeric_stats["zero_coordinates"],

    "hours_min": numeric_stats["hours_min"],
    "hours_max": numeric_stats["hours_max"],
    "hours_mean": hours_mean,
    "zero_hours": numeric_stats["zero_hours"],
    "negative_hours": numeric_stats["negative_hours"],

    "checks": checks,

    "status": "PASS" if all_passed else "REVIEW REQUIRED"
}


with open(
    JSON_REPORT_FILE,
    "w",
    encoding="utf-8"
) as f:

    json.dump(
        report,
        f,
        indent=4,
        default=str
    )


with open(
    REPORT_FILE,
    "w",
    encoding="utf-8"
) as f:

    f.write(
        "FACT VESSEL ACTIVITY VALIDATION REPORT\n"
    )

    f.write("=" * 70 + "\n\n")

    for key, value in report.items():

        f.write(
            f"{key}: {value}\n"
        )


print("\nReports saved:")

print(REPORT_FILE)
print(JSON_REPORT_FILE)

print("\nValidation completed.")