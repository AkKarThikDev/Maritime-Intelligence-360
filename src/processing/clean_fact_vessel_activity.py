import os
import pandas as pd


# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..")
)

INPUT_FILE = os.path.join(
    BASE_DIR,
    "data",
    "processed",
    "gfw",
    "fact_vessel_activity",
    "fact_vessel_activity.csv"
)

OUTPUT_DIR = os.path.join(
    BASE_DIR,
    "data",
    "processed",
    "gfw",
    "fact_vessel_activity"
)

OUTPUT_FILE = os.path.join(
    OUTPUT_DIR,
    "fact_vessel_activity_clean.csv"
)

CHUNK_SIZE = 200_000


# ============================================================
# START
# ============================================================

print("=" * 70)
print("CLEAN FACT VESSEL ACTIVITY")
print("=" * 70)

if not os.path.exists(INPUT_FILE):
    raise FileNotFoundError(
        f"Input file not found:\n{INPUT_FILE}"
    )

os.makedirs(OUTPUT_DIR, exist_ok=True)

input_size_gb = (
    os.path.getsize(INPUT_FILE) / (1024 ** 3)
)

print(f"\nInput file:")
print(INPUT_FILE)

print(f"\nInput size: {input_size_gb:.2f} GB")

print(f"\nChunk size: {CHUNK_SIZE:,}")


# ============================================================
# REMOVE OLD OUTPUT IF IT EXISTS
# ============================================================

if os.path.exists(OUTPUT_FILE):

    print("\nExisting cleaned file found.")

    answer = input(
        "Delete and recreate it? (yes/no): "
    ).strip().lower()

    if answer != "yes":
        print("\nOperation cancelled.")
        raise SystemExit

    os.remove(OUTPUT_FILE)

    print("Old cleaned file deleted.")


# ============================================================
# READ FIRST CHUNK
# ============================================================

print("\nReading file structure...")

first_chunk = pd.read_csv(
    INPUT_FILE,
    nrows=5,
    low_memory=False
)

columns = list(first_chunk.columns)

print("\nColumns detected:")

for i, column in enumerate(columns, start=1):
    print(f"{i:02d}. {column}")


# ============================================================
# PROCESS FILE
# ============================================================

total_rows = 0
clean_rows = 0
duplicates_removed = 0

chunk_number = 0

first_output = True


print("\n" + "=" * 70)
print("CLEANING DATA")
print("=" * 70)


for chunk in pd.read_csv(
    INPUT_FILE,
    chunksize=CHUNK_SIZE,
    low_memory=False
):

    chunk_number += 1

    original_rows = len(chunk)

    total_rows += original_rows

    # --------------------------------------------------------
    # Remove exact duplicate rows within the chunk
    # --------------------------------------------------------

    before = len(chunk)

    chunk = chunk.drop_duplicates(
        keep="first"
    )

    after = len(chunk)

    removed = before - after

    duplicates_removed += removed

    clean_rows += after

    # --------------------------------------------------------
    # Write cleaned chunk
    # --------------------------------------------------------

    chunk.to_csv(
        OUTPUT_FILE,
        mode="w" if first_output else "a",
        header=first_output,
        index=False
    )

    first_output = False

    print(
        f"Chunk {chunk_number:03d} | "
        f"Input: {original_rows:,} | "
        f"Removed: {removed:,} | "
        f"Output: {after:,} | "
        f"Total output: {clean_rows:,}"
    )


# ============================================================
# FINAL SUMMARY
# ============================================================

print("\n" + "=" * 70)
print("CLEANING COMPLETE")
print("=" * 70)

print(
    f"\nOriginal rows       : "
    f"{total_rows:,}"
)

print(
    f"Duplicates removed  : "
    f"{duplicates_removed:,}"
)

print(
    f"Clean rows          : "
    f"{clean_rows:,}"
)

print(
    f"Expected clean rows : "
    f"{total_rows - duplicates_removed:,}"
)


# ============================================================
# VERIFY OUTPUT FILE
# ============================================================

print("\nVerifying cleaned file...")

if not os.path.exists(OUTPUT_FILE):
    raise FileNotFoundError(
        "Cleaned output file was not created."
    )

output_size_gb = (
    os.path.getsize(OUTPUT_FILE)
    / (1024 ** 3)
)

print(
    f"Cleaned file size    : "
    f"{output_size_gb:.2f} GB"
)

print(
    f"\nOutput file:\n"
    f"{OUTPUT_FILE}"
)


# ============================================================
# FINAL STATUS
# ============================================================

if clean_rows == total_rows - duplicates_removed:

    print("\nSTATUS: PASS")

    print(
        "Cleaned FactVesselActivity created successfully."
    )

else:

    print("\nSTATUS: ERROR")

    print(
        "Row-count verification failed."
    )

    raise RuntimeError(
        "Cleaned row count does not match expected count."
    )


print("\n" + "=" * 70)