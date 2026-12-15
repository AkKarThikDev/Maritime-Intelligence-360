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

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "dimensions"
)

OUTPUT_FILE = OUTPUT_DIR / "dim_port.csv"

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# ============================================================
# LOAD DATA
# ============================================================

print("=" * 80)
print("CREATING DIM_PORT")
print("=" * 80)

print(f"\nInput : {INPUT_FILE}")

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


entries = data.get("entries", [])

print(
    f"Port activity events loaded : "
    f"{len(entries):,}"
)

if not entries:
    raise ValueError(
        "No entries found in the GFW port activity file."
    )


# ============================================================
# EXTRACT PORT INFORMATION
# ============================================================

ports = []


def extract_anchorage(
    anchorage,
    source_type
):

    if not isinstance(
        anchorage,
        dict
    ):
        return

    port_id = anchorage.get("id")

    if not port_id:
        return

    ports.append(
        {
            "PortID": str(port_id),
            "PortName": anchorage.get("name"),
            "PortFlag": anchorage.get("flag"),
            "PortLatitude": anchorage.get("lat"),
            "PortLongitude": anchorage.get("lon"),
        }
    )


for entry in entries:

    port_visit = entry.get(
        "port_visit",
        {}
    )

    if not isinstance(
        port_visit,
        dict
    ):
        continue

    # --------------------------------------------------------
    # START ANCHORAGE
    # --------------------------------------------------------

    extract_anchorage(
        port_visit.get(
            "startAnchorage"
        ),
        "start"
    )

    # --------------------------------------------------------
    # INTERMEDIATE ANCHORAGE
    # --------------------------------------------------------

    extract_anchorage(
        port_visit.get(
            "intermediateAnchorage"
        ),
        "intermediate"
    )

    # --------------------------------------------------------
    # END ANCHORAGE
    # --------------------------------------------------------

    extract_anchorage(
        port_visit.get(
            "endAnchorage"
        ),
        "end"
    )


ports_df = pd.DataFrame(
    ports
)


# ============================================================
# EXTRACTION VALIDATION
# ============================================================

print(
    f"\nPort references extracted : "
    f"{len(ports_df):,}"
)

if ports_df.empty:
    raise ValueError(
        "No port/anchorage information was extracted."
    )


# ============================================================
# CLEAN DATA
# ============================================================

ports_df["PortID"] = (
    ports_df["PortID"]
    .astype(str)
    .str.strip()
)

ports_df["PortName"] = (
    ports_df["PortName"]
    .fillna("UNKNOWN")
    .astype(str)
    .str.strip()
)

ports_df["PortFlag"] = (
    ports_df["PortFlag"]
    .fillna("UNKNOWN")
    .astype(str)
    .str.strip()
)

ports_df["PortLatitude"] = pd.to_numeric(
    ports_df["PortLatitude"],
    errors="coerce"
)

ports_df["PortLongitude"] = pd.to_numeric(
    ports_df["PortLongitude"],
    errors="coerce"
)


# ============================================================
# DEDUPLICATE PORTS
# ============================================================

ports_df = (
    ports_df
    .sort_values(
        by=[
            "PortID",
            "PortName"
        ]
    )
    .drop_duplicates(
        subset=["PortID"],
        keep="first"
    )
    .reset_index(drop=True)
)


# ============================================================
# CREATE SURROGATE KEY
# ============================================================

ports_df.insert(
    0,
    "PortKey",
    range(
        1,
        len(ports_df) + 1
    )
)


# ============================================================
# FINAL COLUMN ORDER
# ============================================================

ports_df = ports_df[
    [
        "PortKey",
        "PortID",
        "PortName",
        "PortFlag",
        "PortLatitude",
        "PortLongitude",
    ]
]


# ============================================================
# VALIDATION
# ============================================================

print("\n" + "-" * 80)
print("DIM_PORT VALIDATION")
print("-" * 80)

print(
    f"Unique ports      : "
    f"{len(ports_df):,}"
)

print(
    f"Unique PortIDs    : "
    f"{ports_df['PortID'].nunique():,}"
)

print(
    f"Missing PortID    : "
    f"{ports_df['PortID'].isna().sum():,}"
)

print(
    f"UNKNOWN names     : "
    f"{(ports_df['PortName'] == 'UNKNOWN').sum():,}"
)

print(
    f"Missing Latitude  : "
    f"{ports_df['PortLatitude'].isna().sum():,}"
)

print(
    f"Missing Longitude : "
    f"{ports_df['PortLongitude'].isna().sum():,}"
)


# ============================================================
# COORDINATE VALIDATION
# ============================================================

invalid_latitude = (
    (ports_df["PortLatitude"] < -90)
    |
    (ports_df["PortLatitude"] > 90)
).sum()

invalid_longitude = (
    (ports_df["PortLongitude"] < -180)
    |
    (ports_df["PortLongitude"] > 180)
).sum()

print(
    f"Invalid latitude  : "
    f"{invalid_latitude:,}"
)

print(
    f"Invalid longitude : "
    f"{invalid_longitude:,}"
)


# ============================================================
# SAVE
# ============================================================

ports_df.to_csv(
    OUTPUT_FILE,
    index=False,
    encoding="utf-8"
)

print("\n" + "-" * 80)

print(
    f"Saved successfully:\n"
    f"{OUTPUT_FILE}"
)

print("=" * 80)