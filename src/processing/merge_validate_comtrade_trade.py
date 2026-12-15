import json
from pathlib import Path
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]

MAIN_FILE = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "trade"
    / "comtrade_india_trade_bilateral_raw.json"
)

REPAIR_FILE = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "trade"
    / "comtrade_kuwait_2023_repair.json"
)

FINAL_FILE = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "trade"
    / "comtrade_india_trade_bilateral_final.json"
)


GRAIN_COLUMNS = [
    "period",
    "reporterCode",
    "partnerCode",
    "cmdCode",
    "flowCode",
]


def load_records(path):

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    return data.get("data", [])


def main():

    print("=" * 70)
    print("COMTRADE RAW DATA MERGE + VALIDATION")
    print("=" * 70)

    # --------------------------------------------------------
    # LOAD
    # --------------------------------------------------------

    main_records = load_records(MAIN_FILE)
    repair_records = load_records(REPAIR_FILE)

    print(f"Main dataset records   : {len(main_records):,}")
    print(f"Repair dataset records : {len(repair_records):,}")

    # --------------------------------------------------------
    # MERGE
    # --------------------------------------------------------

    all_records = main_records + repair_records

    print(f"Merged records         : {len(all_records):,}")

    df = pd.DataFrame(all_records)

    # --------------------------------------------------------
    # BASIC VALIDATION
    # --------------------------------------------------------

    print()
    print("BASIC VALIDATION")
    print("-" * 70)

    print(
        "Years:",
        sorted(df["refYear"].dropna().unique().tolist())
    )

    print(
        "Partners:",
        df["partnerCode"].nunique()
    )

    print(
        "Commodities:",
        df["cmdCode"].nunique()
    )

    print(
        "Flows:",
        sorted(df["flowCode"].dropna().unique().tolist())
    )

    # --------------------------------------------------------
    # DUPLICATE VALIDATION
    # --------------------------------------------------------

    duplicate_count = df.duplicated(
        subset=GRAIN_COLUMNS
    ).sum()

    print()
    print("GRAIN VALIDATION")
    print("-" * 70)

    print(
        "Duplicate grain rows:",
        duplicate_count
    )

    # --------------------------------------------------------
    # KUWAIT REPAIR VALIDATION
    # --------------------------------------------------------

    kuwait_2023 = df[
        (df["partnerCode"] == 414)
        & (df["refYear"] == 2023)
    ]

    print(
        "Kuwait 2023 records:",
        len(kuwait_2023)
    )

    # --------------------------------------------------------
    # PRIMARY VALUE VALIDATION
    # --------------------------------------------------------

    null_trade_value = df["primaryValue"].isna().sum()

    print()
    print("TRADE VALUE VALIDATION")
    print("-" * 70)

    print(
        "NULL primaryValue:",
        null_trade_value
    )

    print(
        "Total Trade Value:",
        f"{df['primaryValue'].sum():,.2f}"
    )

    # --------------------------------------------------------
    # COVERAGE
    # --------------------------------------------------------

    expected_partners = {
        784, 156, 842, 682, 702,
        528, 392, 410, 360, 36,
        634, 414, 512, 276, 826
    }

    actual_partners = set(
        df["partnerCode"].dropna().astype(int)
    )

    missing_partners = expected_partners - actual_partners

    expected_commodities = {
        10, 12, 15, 27, 29,
        31, 39, 72, 73, 84,
        85, 86, 87, 88, 89
    }

    actual_commodities = set(
        df["cmdCode"].dropna().astype(int)
    )

    missing_commodities = (
        expected_commodities - actual_commodities
    )

    print()
    print("COVERAGE VALIDATION")
    print("-" * 70)

    print(
        "Missing partners:",
        missing_partners
    )

    print(
        "Missing commodities:",
        missing_commodities
    )

    # --------------------------------------------------------
    # SAVE FINAL DATASET
    # --------------------------------------------------------

    metadata = {
        "source": "UN Comtrade",
        "reporter": "India",
        "reporterCode": 699,
        "years": [2022, 2023, 2024, 2025],
        "partner_count": int(df["partnerCode"].nunique()),
        "commodity_count": int(df["cmdCode"].nunique()),
        "flow_count": int(df["flowCode"].nunique()),
        "record_count": len(df),
        "duplicate_grain_rows": int(duplicate_count),
        "null_primary_value": int(null_trade_value),
    }

    final_output = {
        "metadata": metadata,
        "data": all_records
    }

    with open(
        FINAL_FILE,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            final_output,
            f,
            indent=2,
            ensure_ascii=False
        )

    # --------------------------------------------------------
    # FINAL STATUS
    # --------------------------------------------------------

    passed = (
        len(all_records) == 1719
        and duplicate_count == 0
        and null_trade_value == 0
        and missing_partners == set()
        and missing_commodities == set()
        and len(kuwait_2023) == 24
    )

    print()
    print("=" * 70)

    if passed:
        print("STATUS: PASS ✅")
    else:
        print("STATUS: CHECK REQUIRED ⚠️")

    print("=" * 70)

    print(
        f"Final records: {len(all_records):,}"
    )

    print(
        f"Output: {FINAL_FILE}"
    )


if __name__ == "__main__":
    main()