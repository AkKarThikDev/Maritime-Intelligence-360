
from pathlib import Path

import geopandas as gpd
import pandas as pd


# ============================================================
# PATH CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

SHAPEFILE_PATH = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "country_geography_50m"
    / "ne_50m_admin_0_map_units.shp"
)

OUTPUT_PATH = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "country_centroids.csv"
)


# ============================================================
# VALIDATE INPUT
# ============================================================

if not SHAPEFILE_PATH.exists():
    raise FileNotFoundError(
        f"Shapefile not found:\n{SHAPEFILE_PATH}\n\n"
        "Check that the Natural Earth 50m Admin 0 Map Units "
        "shapefile and its supporting files are extracted "
        "into data/raw/country_geography_50m/."
    )


# ============================================================
# LOAD SHAPEFILE
# ============================================================

print("Loading Natural Earth geography data...")

world = gpd.read_file(SHAPEFILE_PATH)

candidate_columns = [
    "ISO_A3_EH",
    "ISO_A3",
    "ADM0_A3",
    "SOV_A3",
]

available_columns = [
    column
    for column in candidate_columns
    if column in world.columns
]

if not available_columns:
    raise ValueError(
        "No supported country-code columns found.\n"
        f"Available columns: {list(world.columns)}"
    )

name_column = (
    "ADMIN"
    if "ADMIN" in world.columns
    else "NAME"
    if "NAME" in world.columns
    else None
)

if name_column is None:
    raise ValueError(
        "Could not find a country-name column "
        "such as ADMIN or NAME."
    )


# ============================================================
# GENERATE REPRESENTATIVE POINTS
# ============================================================

world = world[
    world.geometry.notna()
    & ~world.geometry.is_empty
].copy()

# Representative points are guaranteed to lie within
# the corresponding geometry.
points = world.geometry.representative_point()

world["Latitude"] = points.y
world["Longitude"] = points.x


# ============================================================
# SELECT A VALID COUNTRY CODE
# ============================================================

invalid_codes = {
    "",
    "-99",
    "NAN",
    "NONE",
    "NULL",
    "UNKNOWN",
}


def choose_country_code(row):
    for column in available_columns:
        value = row.get(column)

        if pd.isna(value):
            continue

        code = str(value).strip().upper()

        if code not in invalid_codes:
            return code

    return None


world["CountryCode"] = world.apply(
    choose_country_code,
    axis=1,
)

result = world[
    [
        name_column,
        "CountryCode",
        "Latitude",
        "Longitude",
    ]
].copy()

result = result.rename(
    columns={name_column: "CountryName"}
)

result = result.dropna(
    subset=[
        "CountryCode",
        "Latitude",
        "Longitude",
    ]
)

result = result[
    result["CountryCode"].isin(invalid_codes) == False
]

# Validate geographic ranges.
result = result[
    result["Latitude"].between(-90, 90)
    & result["Longitude"].between(-180, 180)
].copy()

# Retain one representative point per code.
result = result.drop_duplicates(
    subset=["CountryCode"],
    keep="first",
)


# ============================================================
# ADD GIBRALTAR IF MISSING
# ============================================================

if "GIB" not in set(result["CountryCode"]):
    print(
        "Gibraltar (GIB) is missing from the geography data. "
        "Adding its approximate representative point."
    )

    gibraltar = pd.DataFrame(
        [
            {
                "CountryName": "Gibraltar",
                "CountryCode": "GIB",
                "Latitude": 36.1408,
                "Longitude": -5.3536,
            }
        ]
    )

    result = pd.concat(
        [result, gibraltar],
        ignore_index=True,
    )


# ============================================================
# SAVE OUTPUT
# ============================================================

result = result.sort_values(
    "CountryName"
).reset_index(drop=True)

OUTPUT_PATH.parent.mkdir(
    parents=True,
    exist_ok=True,
)

result.to_csv(
    OUTPUT_PATH,
    index=False,
)


# ============================================================
# SUMMARY
# ============================================================

print("\n" + "=" * 60)
print("COUNTRY GEOGRAPHY PREPARATION")
print("=" * 60)

print(f"Shapefile: {SHAPEFILE_PATH}")
print(f"Code fields checked: {available_columns}")
print(f"Countries exported: {len(result)}")
print(f"Output saved to: {OUTPUT_PATH}")

print("\nSample records:")
print(
    result.head(10).to_string(index=False)
)

gibraltar_check = result[
    result["CountryCode"] == "GIB"
]

if not gibraltar_check.empty:
    print("\nGibraltar record:")
    print(gibraltar_check.to_string(index=False))

print("\nGeography preparation complete.")
