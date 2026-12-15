import json
from pathlib import Path

import pandas as pd


# ============================================================
# PATHS
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_FILE = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "trade"
    / "comtrade_india_trade_raw.json"
)


# ============================================================
# LOAD RAW DATA
# ============================================================

print("=" * 70)
print("UN COMTRADE — RAW TRADE DATA PROFILING")
print("=" * 70)

print(f"Input file:\n{INPUT_FILE}")
print()

if not INPUT_FILE.exists():
    raise FileNotFoundError(
        f"Input file not found:\n{INPUT_FILE}"
    )

with open(
    INPUT_FILE,
    "r",
    encoding="utf-8"
) as f:

    raw_data = json.load(f)


metadata = raw_data.get("metadata", {})
records = raw_data.get("records", [])


df = pd.DataFrame(records)


# ============================================================
# BASIC INFORMATION
# ============================================================

print("=" * 70)
print("BASIC INFORMATION")
print("=" * 70)

print(f"Records              : {len(df):,}")
print(f"Columns              : {len(df.columns)}")

print()

print("Source metadata:")
print(f"Source               : {metadata.get('source')}")
print(f"Reporter             : {metadata.get('reporter')}")
print(f"Partner              : {metadata.get('partner')}")
print(f"Start year           : {metadata.get('start_year')}")
print(f"End year             : {metadata.get('end_year')}")
print(f"Classification       : {metadata.get('classification')}")
print(f"Frequency            : {metadata.get('frequency')}")
print(f"Commodity level      : {metadata.get('commodity_level')}")
print()


# ============================================================
# COLUMN LIST
# ============================================================

print("=" * 70)
print("COLUMNS")
print("=" * 70)

for i, column in enumerate(df.columns, start=1):

    print(f"{i:3}. {column}")

print()


# ============================================================
# YEAR COVERAGE
# ============================================================

print("=" * 70)
print("YEAR COVERAGE")
print("=" * 70)

if "period" in df.columns:

    print(
        df["period"]
        .value_counts()
        .sort_index()
        .to_string()
    )

print()


# ============================================================
# FLOW COVERAGE
# ============================================================

print("=" * 70)
print("FLOW COVERAGE")
print("=" * 70)

if "flowCode" in df.columns:

    print(
        df["flowCode"]
        .value_counts()
        .to_string()
    )

print()

if "_collection_flow_name" in df.columns:

    print(
        df["_collection_flow_name"]
        .value_counts()
        .to_string()
    )

print()


# ============================================================
# COMMODITY COVERAGE
# ============================================================

print("=" * 70)
print("COMMODITY COVERAGE")
print("=" * 70)

commodity_columns = [
    "_collection_cmd_code",
    "_collection_cmd_name",
    "cmdCode",
    "cmdDesc",
]

for column in commodity_columns:

    if column in df.columns:

        print(f"\n{column}:")

        print(
            df[column]
            .value_counts(dropna=False)
            .to_string()
        )


print()


# ============================================================
# REPORTER / PARTNER
# ============================================================

print("=" * 70)
print("REPORTER / PARTNER")
print("=" * 70)

for column in [
    "reporterCode",
    "reporterISO",
    "reporterDesc",
    "partnerCode",
    "partnerISO",
    "partnerDesc",
]:

    if column in df.columns:

        print(
            f"{column:20}: "
            f"{df[column].drop_duplicates().tolist()}"
        )

print()


# ============================================================
# TRADE VALUE
# ============================================================

print("=" * 70)
print("TRADE VALUE")
print("=" * 70)

if "primaryValue" in df.columns:

    df["primaryValue"] = pd.to_numeric(
        df["primaryValue"],
        errors="coerce"
    )

    print(
        f"Total trade value : "
        f"{df['primaryValue'].sum():,.2f}"
    )

    print(
        f"Minimum value     : "
        f"{df['primaryValue'].min():,.2f}"
    )

    print(
        f"Maximum value     : "
        f"{df['primaryValue'].max():,.2f}"
    )

    print(
        f"NULL values       : "
        f"{df['primaryValue'].isna().sum():,}"
    )

print()


# ============================================================
# IMPORT / EXPORT TRADE VALUE
# ============================================================

print("=" * 70)
print("TRADE VALUE BY FLOW")
print("=" * 70)

if "flowCode" in df.columns and "primaryValue" in df.columns:

    flow_summary = (
        df.groupby("flowCode", dropna=False)["primaryValue"]
        .agg(
            Records="count",
            TotalTradeValue="sum",
            AverageTradeValue="mean",
        )
        .reset_index()
    )

    print(flow_summary.to_string(index=False))

print()


# ============================================================
# TRADE VALUE BY YEAR
# ============================================================

print("=" * 70)
print("TRADE VALUE BY YEAR")
print("=" * 70)

if (
    "period" in df.columns
    and "primaryValue" in df.columns
):

    year_summary = (
        df.groupby("period", dropna=False)["primaryValue"]
        .agg(
            Records="count",
            TotalTradeValue="sum",
            AverageTradeValue="mean",
        )
        .reset_index()
    )

    print(
        year_summary.to_string(index=False)
    )

print()


# ============================================================
# TRADE VALUE BY COMMODITY
# ============================================================

print("=" * 70)
print("TRADE VALUE BY COMMODITY")
print("=" * 70)

if (
    "_collection_cmd_code" in df.columns
    and "_collection_cmd_name" in df.columns
    and "primaryValue" in df.columns
):

    commodity_summary = (
        df.groupby(
            [
                "_collection_cmd_code",
                "_collection_cmd_name",
            ],
            dropna=False
        )["primaryValue"]
        .agg(
            Records="count",
            TotalTradeValue="sum",
        )
        .reset_index()
        .sort_values(
            "TotalTradeValue",
            ascending=False
        )
    )

    print(
        commodity_summary.to_string(index=False)
    )

print()


# ============================================================
# QUANTITY
# ============================================================

print("=" * 70)
print("QUANTITY / WEIGHT")
print("=" * 70)

for column in [
    "qty",
    "netWgt",
    "grossWgt",
    "altQty",
]:

    if column in df.columns:

        numeric = pd.to_numeric(
            df[column],
            errors="coerce"
        )

        print(
            f"{column:12} | "
            f"NULL: {numeric.isna().sum():4} | "
            f"Zero: {(numeric == 0).sum():4} | "
            f"Positive: {(numeric > 0).sum():4}"
        )

print()


# ============================================================
# ESTIMATION FLAGS
# ============================================================

print("=" * 70)
print("ESTIMATION FLAGS")
print("=" * 70)

for column in [
    "isQtyEstimated",
    "isNetWgtEstimated",
    "isGrossWgtEstimated",
]:

    if column in df.columns:

        print(f"\n{column}:")

        print(
            df[column]
            .value_counts(dropna=False)
            .to_string()
        )

print()


# ============================================================
# DUPLICATE CHECK
# ============================================================

print("=" * 70)
print("DUPLICATE CHECK")
print("=" * 70)

grain_columns = [
    "period",
    "reporterCode",
    "partnerCode",
    "cmdCode",
    "flowCode",
]

available_grain = [
    column
    for column in grain_columns
    if column in df.columns
]

if available_grain:

    duplicate_count = df.duplicated(
        subset=available_grain,
        keep=False
    ).sum()

    print(
        f"Grain columns      : "
        f"{available_grain}"
    )

    print(
        f"Duplicate rows     : "
        f"{duplicate_count:,}"
    )

    duplicate_groups = (
        df.groupby(
            available_grain,
            dropna=False
        )
        .size()
        .reset_index(name="Count")
    )

    duplicate_groups = duplicate_groups[
        duplicate_groups["Count"] > 1
    ]

    print(
        f"Duplicate groups   : "
        f"{len(duplicate_groups):,}"
    )

print()


# ============================================================
# NULL PROFILE
# ============================================================

print("=" * 70)
print("NULL PROFILE")
print("=" * 70)

null_profile = (
    df.isna()
    .sum()
    .sort_values(ascending=False)
)

for column, count in null_profile.items():

    if count > 0:

        percentage = (
            count / len(df) * 100
        )

        print(
            f"{column:30} "
            f"{count:6,} "
            f"({percentage:6.2f}%)"
        )

print()


# ============================================================
# SAMPLE RECORDS
# ============================================================

print("=" * 70)
print("SAMPLE RECORDS")
print("=" * 70)

display_columns = [
    "period",
    "reporterCode",
    "partnerCode",
    "cmdCode",
    "flowCode",
    "primaryValue",
    "qty",
    "netWgt",
    "grossWgt",
]

display_columns = [
    column
    for column in display_columns
    if column in df.columns
]

print(
    df[display_columns]
    .head(10)
    .to_string(index=False)
)

print()


# ============================================================
# FINAL SUMMARY
# ============================================================

print("=" * 70)
print("PROFILING COMPLETE")
print("=" * 70)

print(
    f"Total records      : {len(df):,}"
)

print(
    f"Years covered      : "
    f"{df['period'].nunique() if 'period' in df.columns else 'N/A'}"
)

print(
    f"Commodities        : "
    f"{df['cmdCode'].nunique() if 'cmdCode' in df.columns else 'N/A'}"
)

print(
    f"Flows              : "
    f"{df['flowCode'].nunique() if 'flowCode' in df.columns else 'N/A'}"
)

print("=" * 70)