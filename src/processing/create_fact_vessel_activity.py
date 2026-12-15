from pathlib import Path
import pandas as pd
import math
import shutil

# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DIR = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "gfw"
    / "vessel_activity"
    / "extracted_chunks"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "gfw"
    / "fact_vessel_activity"
)

OUTPUT_FILE = OUTPUT_DIR / "fact_vessel_activity.csv"

TARGET_ROWS = 16_000_000

# Fixed random seed makes the sampling reproducible.
RANDOM_STATE = 42

# ============================================================
# HELPER FUNCTIONS
# ============================================================


def get_csv_files():
    """Return all raw GFW activity CSV files."""
    files = sorted(RAW_DIR.glob("*.csv"))

    if not files:
        raise FileNotFoundError(
            f"No CSV files found in:\n{RAW_DIR}"
        )

    return files


def count_rows(files):
    """Count rows in all CSV files without loading everything into RAM."""
    total = 0

    print("\nCounting rows in raw chunks...")
    print("-" * 70)

    for index, file in enumerate(files, start=1):

        try:
            rows = sum(
                1
                for _ in open(
                    file,
                    "r",
                    encoding="utf-8",
                    errors="ignore"
                )
            ) - 1

        except Exception:
            # Fallback for problematic files
            rows = len(pd.read_csv(file))

        total += rows

        print(
            f"[{index:>3}/{len(files)}] "
            f"{file.name:<45} "
            f"{rows:>10,} rows"
        )

    return total


def calculate_sample_sizes(files, total_rows):
    """
    Allocate approximately TARGET_ROWS across all chunks
    proportionally to their raw row counts.
    """

    allocations = {}

    for file in files:

        rows = sum(
            1
            for _ in open(
                file,
                "r",
                encoding="utf-8",
                errors="ignore"
            )
        ) - 1

        if rows <= 0:
            allocations[file] = 0
            continue

        allocation = math.floor(
            rows / total_rows * TARGET_ROWS
        )

        # Never request more rows than the chunk contains.
        allocation = min(allocation, rows)

        allocations[file] = allocation

    # Correct rounding difference.
    allocated = sum(allocations.values())
    remaining = TARGET_ROWS - allocated

    if remaining > 0:

        for file in files:

            available = sum(
                1
                for _ in open(
                    file,
                    "r",
                    encoding="utf-8",
                    errors="ignore"
                )
            ) - 1

            extra = min(
                remaining,
                max(0, available - allocations[file])
            )

            allocations[file] += extra
            remaining -= extra

            if remaining == 0:
                break

    return allocations


def process_chunk(file, target_rows, output_file, first_file):
    """
    Read one chunk, deterministically sample rows,
    and append them to the final fact table.
    """

    print(f"\nProcessing: {file.name}")

    df = pd.read_csv(file)

    original_rows = len(df)

    if original_rows == 0:
        print("  Empty file - skipped.")
        return 0

    if target_rows >= original_rows:
        sampled = df
    else:
        sampled = df.sample(
            n=target_rows,
            random_state=RANDOM_STATE
        )

    # Sort sampled rows for cleaner downstream processing.
    sort_columns = [
        column
        for column in [
            "date",
            "entryTimestamp",
            "vesselId",
            "mmsi"
        ]
        if column in sampled.columns
    ]

    if sort_columns:
        sampled = sampled.sort_values(
            by=sort_columns
        )

    # Write header only for the first chunk.
    sampled.to_csv(
        output_file,
        mode="w" if first_file else "a",
        header=first_file,
        index=False
    )

    print(
        f"  Raw rows      : {original_rows:,}"
    )

    print(
        f"  Selected rows : {len(sampled):,}"
    )

    print(
        f"  Reduction     : "
        f"{(1 - len(sampled) / original_rows) * 100:.2f}%"
    )

    return len(sampled)


# ============================================================
# MAIN
# ============================================================


def main():

    print("=" * 70)
    print("GFW → FactVesselActivity Builder")
    print("=" * 70)

    print(f"\nProject root:")
    print(PROJECT_ROOT)

    print(f"\nRaw directory:")
    print(RAW_DIR)

    print(f"\nOutput directory:")
    print(OUTPUT_DIR)

    # --------------------------------------------------------
    # Check raw data
    # --------------------------------------------------------

    files = get_csv_files()

    print(
        f"\nRaw CSV chunks found: {len(files):,}"
    )

    # --------------------------------------------------------
    # Count raw rows
    # --------------------------------------------------------

    total_rows = count_rows(files)

    print("\n" + "=" * 70)
    print(f"TOTAL RAW ROWS : {total_rows:,}")
    print(f"TARGET ROWS    : {TARGET_ROWS:,}")
    print("=" * 70)

    if total_rows <= TARGET_ROWS:
        print(
            "\nRaw dataset is already below the target."
        )

        target_ratio = 1.0

    else:
        target_ratio = TARGET_ROWS / total_rows

        print(
            f"\nSampling ratio: {target_ratio:.4f}"
        )

    # --------------------------------------------------------
    # Create output directory
    # --------------------------------------------------------

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # --------------------------------------------------------
    # Safety check
    # --------------------------------------------------------

    if OUTPUT_FILE.exists():

        backup_file = OUTPUT_DIR / (
            "fact_vessel_activity_previous.csv"
        )

        print(
            "\nExisting output found."
        )

        print(
            f"Moving existing file to:\n{backup_file}"
        )

        shutil.move(
            OUTPUT_FILE,
            backup_file
        )

    # --------------------------------------------------------
    # Calculate proportional allocation
    # --------------------------------------------------------

    allocations = {}

    if total_rows <= TARGET_ROWS:

        for file in files:

            rows = sum(
                1
                for _ in open(
                    file,
                    "r",
                    encoding="utf-8",
                    errors="ignore"
                )
            ) - 1

            allocations[file] = rows

    else:

        print(
            "\nCalculating proportional sample sizes..."
        )

        allocations = calculate_sample_sizes(
            files,
            total_rows
        )

    # --------------------------------------------------------
    # Process chunks
    # --------------------------------------------------------

    total_selected = 0

    print("\n" + "=" * 70)
    print("CREATING FINAL FACT VESSEL ACTIVITY")
    print("=" * 70)

    for index, file in enumerate(files, start=1):

        target_rows = allocations[file]

        if target_rows <= 0:
            continue

        print(
            f"\n[{index}/{len(files)}]"
        )

        selected = process_chunk(
            file=file,
            target_rows=target_rows,
            output_file=OUTPUT_FILE,
            first_file=(index == 1)
        )

        total_selected += selected

        print(
            f"  Running total: {total_selected:,}"
        )

    # --------------------------------------------------------
    # Final summary
    # --------------------------------------------------------

    print("\n" + "=" * 70)
    print("FACT VESSEL ACTIVITY CREATION COMPLETE")
    print("=" * 70)

    print(
        f"\nRaw rows      : {total_rows:,}"
    )

    print(
        f"Final rows    : {total_selected:,}"
    )

    print(
        f"Target rows   : {TARGET_ROWS:,}"
    )

    print(
        f"\nOutput file:"
    )

    print(
        OUTPUT_FILE
    )

    if OUTPUT_FILE.exists():

        size_gb = (
            OUTPUT_FILE.stat().st_size
            / (1024 ** 3)
        )

        print(
            f"\nOutput size   : {size_gb:.2f} GB"
        )

    print(
        "\nRAW DATA WAS NOT MODIFIED."
    )

    print(
        "\nNext step:"
    )

    print(
        "Validate FactVesselActivity before loading MySQL."
    )


if __name__ == "__main__":
    main()