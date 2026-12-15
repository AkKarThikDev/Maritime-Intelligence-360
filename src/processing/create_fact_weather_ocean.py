import os
import glob
import pandas as pd

# ============================================================
# CONFIG
# ============================================================

BATCH_DIR = (
    r"data/raw/weather_ocean/production/batch_results"
)

CORRECTION_DIR = (
    r"data/raw/weather_ocean/production/corrections"
)

OUTPUT_DIR = (
    r"data/processed/weather_ocean"
)

OUTPUT_FILE = os.path.join(
    OUTPUT_DIR,
    "fact_weather_ocean.csv"
)

EXPECTED_LOCATIONS = 1000
EXPECTED_DAYS = 1461
EXPECTED_ROWS = (
    EXPECTED_LOCATIONS * EXPECTED_DAYS
)

EXPECTED_COLUMNS = [
    "LocationKey",
    "DateKey",
    "CurrentSpeedMean",
    "CurrentSpeedMax",
    "EastwardCurrentMean",
    "NorthwardCurrentMean",
    "EastwardCurrentMax",
    "NorthwardCurrentMax",
]


# ============================================================
# HEADER
# ============================================================

print("=" * 70)
print("CREATING FINAL FACT WEATHER OCEAN")
print("=" * 70)


# ============================================================
# FIND BATCH FILES
# ============================================================

batch_files = sorted(
    glob.glob(
        os.path.join(
            BATCH_DIR,
            "batch_*.csv"
        )
    )
)

print(
    f"Original batch files : "
    f"{len(batch_files)}"
)

if len(batch_files) != 796:

    raise ValueError(
        f"Expected 796 batch files, "
        f"found {len(batch_files)}."
    )


# ============================================================
# FIND CORRECTION FILES
# ============================================================

correction_files = sorted(
    glob.glob(
        os.path.join(
            CORRECTION_DIR,
            "weather_ocean_*.csv"
        )
    )
)

print(
    f"Correction files     : "
    f"{len(correction_files)}"
)

if len(correction_files) != 4:

    raise ValueError(
        f"Expected 4 correction files, "
        f"found {len(correction_files)}."
    )


# ============================================================
# READ ORIGINAL BATCH FILES
# ============================================================

frames = []

rows_collected = 0

print()
print("Reading original batches...")

for i, file in enumerate(
    batch_files,
    start=1
):

    df = pd.read_csv(
        file
    )

    # --------------------------------------------------------
    # COLUMN CHECK
    # --------------------------------------------------------

    if list(df.columns) != EXPECTED_COLUMNS:

        raise ValueError(
            f"Unexpected columns in {file}"
        )

    frames.append(
        df
    )

    rows_collected += len(df)

    if (
        i % 50 == 0
        or i == len(batch_files)
    ):

        print(
            f"[{i:03d}/{len(batch_files)}] "
            f"Rows: {rows_collected:,}"
        )


# ============================================================
# READ CORRECTION FILES
# ============================================================

print()
print("Reading correction files...")

correction_rows = 0

for file in correction_files:

    df = pd.read_csv(
        file
    )

    if list(df.columns) != EXPECTED_COLUMNS:

        raise ValueError(
            f"Unexpected columns in {file}"
        )

    print(
        f"{os.path.basename(file)} : "
        f"{len(df):,} rows"
    )

    if len(df) != EXPECTED_DAYS:

        raise ValueError(
            f"{file} does not contain "
            f"{EXPECTED_DAYS} rows."
        )

    # Ensure each correction contains only
    # one LocationKey
    if df["LocationKey"].nunique() != 1:

        raise ValueError(
            f"{file} contains multiple locations."
        )

    frames.append(
        df
    )

    correction_rows += len(df)


# ============================================================
# COMBINE
# ============================================================

print()
print("Combining all weather/ocean data...")

fact = pd.concat(
    frames,
    ignore_index=True
)

print(
    f"Combined rows : "
    f"{len(fact):,}"
)


# ============================================================
# DUPLICATE VALIDATION
# ============================================================

duplicates = fact.duplicated(
    [
        "LocationKey",
        "DateKey"
    ]
).sum()

print()
print(
    f"Duplicate Location-Date pairs : "
    f"{duplicates:,}"
)

if duplicates != 0:

    duplicate_rows = (
        fact[
            fact.duplicated(
                [
                    "LocationKey",
                    "DateKey"
                ],
                keep=False
            )
        ]
        .sort_values(
            [
                "LocationKey",
                "DateKey"
            ]
        )
    )

    print(
        duplicate_rows.head(20)
    )

    raise ValueError(
        "Duplicate Location-Date pairs detected."
    )


# ============================================================
# NULL VALIDATION
# ============================================================

print()
print("NULL validation:")

null_counts = fact[
    EXPECTED_COLUMNS
].isna().sum()

print(
    null_counts
)

if null_counts.sum() != 0:

    raise ValueError(
        "NULL values detected."
    )


# ============================================================
# DATE VALIDATION
# ============================================================

min_date = int(
    fact["DateKey"].min()
)

max_date = int(
    fact["DateKey"].max()
)

print()
print(
    f"Date range : "
    f"{min_date} → {max_date}"
)

if min_date != 20220101:

    raise ValueError(
        f"Unexpected minimum date: "
        f"{min_date}"
    )

if max_date != 20251231:

    raise ValueError(
        f"Unexpected maximum date: "
        f"{max_date}"
    )


# ============================================================
# LOCATION VALIDATION
# ============================================================

unique_locations = (
    fact["LocationKey"]
    .nunique()
)

print(
    f"Unique locations : "
    f"{unique_locations:,}"
)

if unique_locations != EXPECTED_LOCATIONS:

    raise ValueError(
        f"Expected "
        f"{EXPECTED_LOCATIONS} locations, "
        f"found {unique_locations}."
    )


# ============================================================
# DAYS PER LOCATION
# ============================================================

days_per_location = (
    fact.groupby(
        "LocationKey"
    )["DateKey"]
    .nunique()
)

print(
    f"Minimum days/location : "
    f"{days_per_location.min()}"
)

print(
    f"Maximum days/location : "
    f"{days_per_location.max()}"
)

if (
    days_per_location.min()
    != EXPECTED_DAYS
    or
    days_per_location.max()
    != EXPECTED_DAYS
):

    raise ValueError(
        "Not every location contains "
        f"{EXPECTED_DAYS} days."
    )


# ============================================================
# ROW COUNT VALIDATION
# ============================================================

print()
print(
    f"Expected rows : "
    f"{EXPECTED_ROWS:,}"
)

print(
    f"Actual rows   : "
    f"{len(fact):,}"
)

if len(fact) != EXPECTED_ROWS:

    raise ValueError(
        f"Expected {EXPECTED_ROWS:,} rows, "
        f"found {len(fact):,}."
    )


# ============================================================
# NUMERIC VALIDATION
# ============================================================

numeric_columns = [
    "CurrentSpeedMean",
    "CurrentSpeedMax",
    "EastwardCurrentMean",
    "NorthwardCurrentMean",
    "EastwardCurrentMax",
    "NorthwardCurrentMax",
]

for column in numeric_columns:

    if not pd.api.types.is_numeric_dtype(
        fact[column]
    ):

        raise ValueError(
            f"{column} is not numeric."
        )


# Current speed cannot be negative
if (
    fact["CurrentSpeedMean"] < 0
).any():

    raise ValueError(
        "Negative CurrentSpeedMean detected."
    )

if (
    fact["CurrentSpeedMax"] < 0
).any():

    raise ValueError(
        "Negative CurrentSpeedMax detected."
    )


# ============================================================
# SORT
# ============================================================

fact = fact.sort_values(
    [
        "LocationKey",
        "DateKey"
    ]
).reset_index(
    drop=True
)


# ============================================================
# SAVE
# ============================================================

os.makedirs(
    OUTPUT_DIR,
    exist_ok=True
)

fact.to_csv(
    OUTPUT_FILE,
    index=False
)


# ============================================================
# FINAL VALIDATION
# ============================================================

saved_rows = sum(
    1
    for _ in open(
        OUTPUT_FILE,
        "r",
        encoding="utf-8"
    )
) - 1

print()
print("=" * 70)
print("FINAL VALIDATION")
print("=" * 70)

print(
    f"Original batches : "
    f"{len(batch_files)}"
)

print(
    f"Correction files : "
    f"{len(correction_files)}"
)

print(
    f"Original rows    : "
    f"{rows_collected:,}"
)

print(
    f"Correction rows  : "
    f"{correction_rows:,}"
)

print(
    f"Final rows       : "
    f"{len(fact):,}"
)

print(
    f"CSV rows         : "
    f"{saved_rows:,}"
)

print(
    f"Locations        : "
    f"{fact['LocationKey'].nunique():,}"
)

print(
    f"Days/location    : "
    f"{fact.groupby('LocationKey')['DateKey'].nunique().min()} "
    f"– "
    f"{fact.groupby('LocationKey')['DateKey'].nunique().max()}"
)

print(
    f"Output           : "
    f"{OUTPUT_FILE}"
)


# ============================================================
# PASS / FAIL
# ============================================================

if (
    len(fact) == EXPECTED_ROWS
    and saved_rows == EXPECTED_ROWS
    and fact["LocationKey"].nunique()
    == EXPECTED_LOCATIONS
    and duplicates == 0
    and null_counts.sum() == 0
):

    print()
    print(
        "PASS — FACT WEATHER OCEAN CREATED SUCCESSFULLY."
    )

else:

    raise ValueError(
        "FINAL FACT WEATHER OCEAN VALIDATION FAILED."
    )