import pandas as pd
from pathlib import Path


# ============================================================
# CONFIGURATION
# ============================================================

INPUT_FILE = Path(
    "data/raw/gfw/fishing_effort/fishing_effort_all_years.csv"
)

OUTPUT_DIR = Path(
    "data/processed/gfw/fishing_effort"
)

OUTPUT_FILE = OUTPUT_DIR / "fact_fishing_effort.csv"


# ============================================================
# CREATE OUTPUT DIRECTORY
# ============================================================

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# ============================================================
# LOAD DATA
# ============================================================

print("=" * 70)
print("FACT FISHING EFFORT PROCESSING")
print("=" * 70)

print(f"Input: {INPUT_FILE}")

if not INPUT_FILE.exists():
    raise SystemExit(
        f"ERROR: Input file not found:\n{INPUT_FILE}"
    )

df = pd.read_csv(INPUT_FILE)

print(
    f"Source rows: {len(df):,}"
)


# ============================================================
# REQUIRED COLUMNS
# ============================================================

required_columns = [
    "DateKey",
    "FlagCode",
    "GearType",
    "FishingHours",
    "FishingVessels"
]

missing = [
    column
    for column in required_columns
    if column not in df.columns
]

if missing:
    raise SystemExit(
        f"ERROR: Missing columns: {missing}"
    )


# ============================================================
# CLEAN DATA
# ============================================================

df["DateKey"] = pd.to_numeric(
    df["DateKey"],
    errors="coerce"
)

df["FishingHours"] = pd.to_numeric(
    df["FishingHours"],
    errors="coerce"
)

df["FishingVessels"] = pd.to_numeric(
    df["FishingVessels"],
    errors="coerce"
)


df["FlagCode"] = (
    df["FlagCode"]
    .fillna("UNKNOWN")
    .replace("", "UNKNOWN")
    .astype(str)
    .str.upper()
)


df["GearType"] = (
    df["GearType"]
    .fillna("UNKNOWN")
    .replace("", "UNKNOWN")
    .astype(str)
    .str.lower()
)


# ============================================================
# REMOVE INVALID RECORDS
# ============================================================

before = len(df)

df = df.dropna(
    subset=[
        "DateKey",
        "FishingHours",
        "FishingVessels"
    ]
).copy()

df = df[
    df["FishingHours"] >= 0
].copy()

df = df[
    df["FishingVessels"] >= 0
].copy()

after = len(df)

print(
    f"Rows removed during cleaning: "
    f"{before - after:,}"
)


# ============================================================
# VALIDATE DATE RANGE
# ============================================================

df = df[
    (df["DateKey"] >= 20220101)
    &
    (df["DateKey"] <= 20251201)
].copy()


# ============================================================
# AGGREGATE AT FACT GRAIN
# ============================================================

fact_df = (
    df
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


# ============================================================
# VALIDATE DUPLICATE FACT KEYS
# ============================================================

duplicates = fact_df.duplicated(
    subset=[
        "DateKey",
        "FlagCode",
        "GearType"
    ]
).sum()

print(
    f"Duplicate fact keys: {duplicates}"
)

if duplicates != 0:
    raise SystemExit(
        "ERROR: Duplicate fact keys remain."
    )


# ============================================================
# FINAL COLUMN ORDER
# ============================================================

fact_df = fact_df[
    [
        "DateKey",
        "FlagCode",
        "GearType",
        "FishingHours",
        "FishingVessels"
    ]
]


# ============================================================
# SORT
# ============================================================

fact_df = fact_df.sort_values(
    [
        "DateKey",
        "FlagCode",
        "GearType"
    ]
).reset_index(drop=True)


# ============================================================
# FINAL VALIDATION
# ============================================================

print()
print("=" * 70)
print("FINAL VALIDATION")
print("=" * 70)

print(
    f"Rows              : {len(fact_df):,}"
)

print(
    f"Unique dates      : "
    f"{fact_df['DateKey'].nunique():,}"
)

print(
    f"Unique flags      : "
    f"{fact_df['FlagCode'].nunique():,}"
)

print(
    f"Unique gear types : "
    f"{fact_df['GearType'].nunique():,}"
)

print(
    f"Date range        : "
    f"{fact_df['DateKey'].min()} → "
    f"{fact_df['DateKey'].max()}"
)

print(
    f"Fishing hours     : "
    f"{fact_df['FishingHours'].sum():,.2f}"
)

print(
    f"Fishing vessels   : "
    f"{fact_df['FishingVessels'].sum():,.0f}"
)

print(
    f"NULL DateKey      : "
    f"{fact_df['DateKey'].isna().sum():,}"
)

print(
    f"NULL hours        : "
    f"{fact_df['FishingHours'].isna().sum():,}"
)

print(
    f"NULL vessels      : "
    f"{fact_df['FishingVessels'].isna().sum():,}"
)

print(
    f"Negative hours    : "
    f"{(fact_df['FishingHours'] < 0).sum():,}"
)

print(
    f"Negative vessels  : "
    f"{(fact_df['FishingVessels'] < 0).sum():,}"
)


# ============================================================
# SAVE
# ============================================================

fact_df.to_csv(
    OUTPUT_FILE,
    index=False
)

print()
print(
    f"Output saved: {OUTPUT_FILE}"
)

print(
    f"Output size : "
    f"{OUTPUT_FILE.stat().st_size / 1024 / 1024:.2f} MB"
)


# ============================================================
# SUCCESS
# ============================================================

print()
print("=" * 70)
print("FACT FISHING EFFORT PROCESSING COMPLETE")
print("=" * 70)