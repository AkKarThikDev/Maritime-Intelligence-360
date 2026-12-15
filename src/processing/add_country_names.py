import pandas as pd
import pycountry
from pathlib import Path


# ============================================================
# CONFIGURATION
# ============================================================

INPUT_FILE = Path(
    "data/processed/dimensions/dim_country.csv"
)

OUTPUT_FILE = Path(
    "data/processed/dimensions/dim_country.csv"
)


# ============================================================
# COUNTRY CODE → COUNTRY NAME
# ============================================================

def get_country_name(code):
    """
    Convert ISO Alpha-3 country code to country name.
    UNKNOWN is preserved as Unknown.
    """

    if pd.isna(code):
        return "Unknown"

    code = str(code).strip().upper()

    if code in ("", "UNKNOWN"):
        return "Unknown"

    country = pycountry.countries.get(alpha_3=code)

    if country:
        return country.name

    # Keep unmapped codes visible instead of silently losing them
    return f"Unknown ({code})"


# ============================================================
# MAIN
# ============================================================

def main():

    print("=" * 70)
    print("COUNTRY CODE → COUNTRY NAME")
    print("=" * 70)

    print(f"\nInput : {INPUT_FILE}")

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Country dimension file not found:\n{INPUT_FILE}"
        )

    df = pd.read_csv(INPUT_FILE)

    print(f"Rows  : {len(df):,}")

    # Convert country codes
    df["CountryName"] = df["CountryCode"].apply(get_country_name)

    # Ensure UNKNOWN member is clean
    df.loc[
        df["CountryKey"] == 0,
        "CountryCode"
    ] = "UNKNOWN"

    df.loc[
        df["CountryKey"] == 0,
        "CountryName"
    ] = "Unknown"

    # Reorder columns
    df = df[
        [
            "CountryKey",
            "CountryCode",
            "CountryName"
        ]
    ]

    # Display result
    print("\nCountry dimension preview:")
    print(df.head(15).to_string(index=False))

    # Check unmapped codes
    unmapped = df[
        df["CountryName"].str.startswith("Unknown (", na=False)
    ]

    print(f"\nUnmapped country codes: {len(unmapped)}")

    if len(unmapped) > 0:
        print("\nUnmapped codes:")
        print(
            unmapped[
                ["CountryKey", "CountryCode", "CountryName"]
            ].to_string(index=False)
        )

    # Save
    df.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8"
    )

    print("\n" + "=" * 70)
    print("COUNTRY NAME CONVERSION COMPLETE")
    print("=" * 70)
    print(f"Output: {OUTPUT_FILE}")
    print(f"Rows  : {len(df):,}")
    print("=" * 70)


if __name__ == "__main__":
    main()