import os
import getpass
from decimal import Decimal, ROUND_HALF_UP

import pandas as pd
import mysql.connector


# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../..")
)

DIM_COMMODITY_FILE = os.path.join(
    BASE_DIR,
    "data",
    "processed",
    "dimensions",
    "dim_commodity.csv"
)

DIM_TRADE_FLOW_FILE = os.path.join(
    BASE_DIR,
    "data",
    "processed",
    "dimensions",
    "dim_trade_flow.csv"
)

FACT_TRADE_FILE = os.path.join(
    BASE_DIR,
    "data",
    "processed",
    "trade",
    "fact_trade.csv"
)

DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "database": "maritime_intelligence"
}


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def get_mysql_connection():
    """
    Create MySQL connection using password entered securely
    in the terminal.
    """

    password = getpass.getpass("Enter MySQL password: ")

    return mysql.connector.connect(
        host=DB_CONFIG["host"],
        port=DB_CONFIG["port"],
        user=DB_CONFIG["user"],
        password=password,
        database=DB_CONFIG["database"]
    )


def money_decimal(value):
    """
    Convert a numeric value into a Decimal rounded to 2 decimals,
    matching MySQL DECIMAL(20,2).
    """

    return Decimal(str(value)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )


# ============================================================
# HEADER
# ============================================================

print("=" * 70)
print("LOAD TRADE DATA TO MYSQL")
print("=" * 70)


# ============================================================
# CHECK SOURCE FILES
# ============================================================

print("\nChecking source files...")

required_files = [
    DIM_COMMODITY_FILE,
    DIM_TRADE_FLOW_FILE,
    FACT_TRADE_FILE
]

for file_path in required_files:

    if not os.path.exists(file_path):
        raise FileNotFoundError(
            f"Required file not found:\n{file_path}"
        )

    print(f"Found: {file_path}")


# ============================================================
# LOAD CSV FILES
# ============================================================

print("\nLoading Trade CSV files...")

dim_commodity = pd.read_csv(
    DIM_COMMODITY_FILE,
    dtype={
        "CommodityKey": "int64",
        "HSCode": "string",
        "CommodityName": "string"
    }
)

dim_trade_flow = pd.read_csv(
    DIM_TRADE_FLOW_FILE,
    dtype={
        "TradeFlowKey": "int64",
        "FlowCode": "string",
        "FlowName": "string"
    }
)

fact_trade = pd.read_csv(
    FACT_TRADE_FILE
)

print(f"DimCommodity rows : {len(dim_commodity):,}")
print(f"DimTradeFlow rows : {len(dim_trade_flow):,}")
print(f"FactTrade rows    : {len(fact_trade):,}")


# ============================================================
# SOURCE VALIDATION
# ============================================================

print("\n" + "=" * 70)
print("SOURCE VALIDATION")
print("=" * 70)

source_checks = {}


# Expected row counts
source_checks["DimCommodity rows"] = (
    len(dim_commodity) == 15
)

source_checks["DimTradeFlow rows"] = (
    len(dim_trade_flow) == 2
)

source_checks["FactTrade rows"] = (
    len(fact_trade) == 1719
)


# Required columns
required_commodity_columns = {
    "CommodityKey",
    "HSCode",
    "CommodityName"
}

required_flow_columns = {
    "TradeFlowKey",
    "FlowCode",
    "FlowName"
}

required_fact_columns = {
    "TradeKey",
    "DateKey",
    "ReporterCountryKey",
    "PartnerCountryKey",
    "CommodityKey",
    "TradeFlowKey",
    "TradeValueUSD"
}

source_checks["DimCommodity columns"] = (
    required_commodity_columns.issubset(
        set(dim_commodity.columns)
    )
)

source_checks["DimTradeFlow columns"] = (
    required_flow_columns.issubset(
        set(dim_trade_flow.columns)
    )
)

source_checks["FactTrade columns"] = (
    required_fact_columns.issubset(
        set(fact_trade.columns)
    )
)


# Unique dimension keys
source_checks["Unique CommodityKeys"] = (
    dim_commodity["CommodityKey"].nunique()
    == len(dim_commodity)
)

source_checks["Unique TradeFlowKeys"] = (
    dim_trade_flow["TradeFlowKey"].nunique()
    == len(dim_trade_flow)
)


# Unique TradeKeys
source_checks["Unique TradeKeys"] = (
    fact_trade["TradeKey"].nunique()
    == len(fact_trade)
)


# Duplicate fact grain
duplicate_fact_grain = fact_trade.duplicated(
    subset=[
        "DateKey",
        "ReporterCountryKey",
        "PartnerCountryKey",
        "CommodityKey",
        "TradeFlowKey"
    ]
).sum()

source_checks["No duplicate fact grain"] = (
    duplicate_fact_grain == 0
)


# NULL validation
fact_null_count = int(
    fact_trade[
        [
            "TradeKey",
            "DateKey",
            "ReporterCountryKey",
            "PartnerCountryKey",
            "CommodityKey",
            "TradeFlowKey",
            "TradeValueUSD"
        ]
    ].isnull().sum().sum()
)

source_checks["No NULL FactTrade values"] = (
    fact_null_count == 0
)


# Trade value validation
fact_trade["TradeValueUSD"] = pd.to_numeric(
    fact_trade["TradeValueUSD"],
    errors="raise"
)

source_trade_value = sum(
    money_decimal(value)
    for value in fact_trade["TradeValueUSD"]
)

source_checks["Trade values non-negative"] = (
    (fact_trade["TradeValueUSD"] >= 0).all()
)


# Print source validation
for check_name, result in source_checks.items():

    status = "PASS" if result else "FAIL"

    print(f"{check_name:<35}: {status}")


if not all(source_checks.values()):

    raise ValueError(
        "\nSource validation failed. "
        "MySQL loading has been stopped."
    )

print("\nSource validation: PASS")


# ============================================================
# CONNECT TO MYSQL
# ============================================================

print("\nConnecting to MySQL...")

conn = get_mysql_connection()

# IMPORTANT:
# buffered=True prevents the "Unread result found" problem
cursor = conn.cursor(buffered=True)

print("MySQL connection: OK")


# ============================================================
# LOAD / VALIDATE INSIDE TRANSACTION
# ============================================================

try:

    # ========================================================
    # CURRENT MYSQL COUNTS
    # ========================================================

    print("\n" + "=" * 70)
    print("CURRENT MYSQL TRADE DATA")
    print("=" * 70)

    cursor.execute(
        "SELECT COUNT(*) FROM dim_commodity"
    )
    existing_commodity_count = cursor.fetchone()[0]

    cursor.execute(
        "SELECT COUNT(*) FROM dim_trade_flow"
    )
    existing_flow_count = cursor.fetchone()[0]

    cursor.execute(
        "SELECT COUNT(*) FROM fact_trade"
    )
    existing_fact_count = cursor.fetchone()[0]

    print(
        f"Existing DimCommodity : "
        f"{existing_commodity_count:,}"
    )

    print(
        f"Existing DimTradeFlow : "
        f"{existing_flow_count:,}"
    )

    print(
        f"Existing FactTrade    : "
        f"{existing_fact_count:,}"
    )


    # ========================================================
    # CLEAR EXISTING TRADE DATA
    # ========================================================

    print("\n" + "=" * 70)
    print("CLEARING EXISTING TRADE DATA")
    print("=" * 70)

    # IMPORTANT:
    # FactTrade references both dimensions.
    # Therefore FactTrade MUST be deleted first.

    cursor.execute(
        "DELETE FROM fact_trade"
    )

    print(
        f"FactTrade rows removed    : "
        f"{cursor.rowcount:,}"
    )

    # Now the child table is empty,
    # so the parent dimensions can safely be cleared.

    cursor.execute(
        "DELETE FROM dim_trade_flow"
    )

    print(
        f"DimTradeFlow rows removed : "
        f"{cursor.rowcount:,}"
    )

    cursor.execute(
        "DELETE FROM dim_commodity"
    )

    print(
        f"DimCommodity rows removed : "
        f"{cursor.rowcount:,}"
    )


    # ========================================================
    # LOAD DIM COMMODITY
    # ========================================================

    print("\n" + "=" * 70)
    print("LOADING DIM COMMODITY")
    print("=" * 70)

    commodity_sql = """
        INSERT INTO dim_commodity
        (
            CommodityKey,
            HSCode,
            CommodityName
        )
        VALUES (%s, %s, %s)
    """

    commodity_values = []

    for _, row in dim_commodity.iterrows():

        commodity_values.append(
            (
                int(row["CommodityKey"]),
                str(row["HSCode"]),
                str(row["CommodityName"])
            )
        )

    cursor.executemany(
        commodity_sql,
        commodity_values
    )

    print(
        f"Inserted rows: {cursor.rowcount:,}"
    )


    # ========================================================
    # LOAD DIM TRADE FLOW
    # ========================================================

    print("\n" + "=" * 70)
    print("LOADING DIM TRADE FLOW")
    print("=" * 70)

    flow_sql = """
        INSERT INTO dim_trade_flow
        (
            TradeFlowKey,
            FlowCode,
            FlowName
        )
        VALUES (%s, %s, %s)
    """

    flow_values = []

    for _, row in dim_trade_flow.iterrows():

        flow_values.append(
            (
                int(row["TradeFlowKey"]),
                str(row["FlowCode"]),
                str(row["FlowName"])
            )
        )

    cursor.executemany(
        flow_sql,
        flow_values
    )

    print(
        f"Inserted rows: {cursor.rowcount:,}"
    )


    # ========================================================
    # LOAD FACT TRADE
    # ========================================================

    print("\n" + "=" * 70)
    print("LOADING FACT TRADE")
    print("=" * 70)

    fact_sql = """
        INSERT INTO fact_trade
        (
            TradeKey,
            DateKey,
            ReporterCountryKey,
            PartnerCountryKey,
            CommodityKey,
            TradeFlowKey,
            TradeValueUSD
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    """

    fact_values = []

    for _, row in fact_trade.iterrows():

        trade_value = money_decimal(
            row["TradeValueUSD"]
        )

        fact_values.append(
            (
                int(row["TradeKey"]),
                int(row["DateKey"]),
                int(row["ReporterCountryKey"]),
                int(row["PartnerCountryKey"]),
                int(row["CommodityKey"]),
                int(row["TradeFlowKey"]),
                trade_value
            )
        )

    cursor.executemany(
        fact_sql,
        fact_values
    )

    print(
        f"Inserted rows: {cursor.rowcount:,}"
    )


    # ========================================================
    # MYSQL VALIDATION
    # ========================================================

    print("\n" + "=" * 70)
    print("MYSQL VALIDATION")
    print("=" * 70)


    # --------------------------------------------------------
    # Row counts
    # --------------------------------------------------------

    cursor.execute(
        "SELECT COUNT(*) FROM dim_commodity"
    )

    mysql_commodity_rows = cursor.fetchone()[0]

    cursor.execute(
        "SELECT COUNT(*) FROM dim_trade_flow"
    )

    mysql_flow_rows = cursor.fetchone()[0]

    cursor.execute(
        "SELECT COUNT(*) FROM fact_trade"
    )

    mysql_fact_rows = cursor.fetchone()[0]

    print(
        f"\nDimCommodity rows : "
        f"{mysql_commodity_rows:,}"
    )

    print(
        f"DimTradeFlow rows : "
        f"{mysql_flow_rows:,}"
    )

    print(
        f"FactTrade rows    : "
        f"{mysql_fact_rows:,}"
    )


    # --------------------------------------------------------
    # Unique TradeKeys
    # --------------------------------------------------------

    cursor.execute("""
        SELECT COUNT(DISTINCT TradeKey)
        FROM fact_trade
    """)

    unique_trade_keys = cursor.fetchone()[0]

    print(
        f"Unique TradeKeys   : "
        f"{unique_trade_keys:,}"
    )


    # --------------------------------------------------------
    # Duplicate fact grain
    # --------------------------------------------------------

    cursor.execute("""
        SELECT COUNT(*)
        FROM
        (
            SELECT
                DateKey,
                ReporterCountryKey,
                PartnerCountryKey,
                CommodityKey,
                TradeFlowKey,
                COUNT(*) AS cnt
            FROM fact_trade
            GROUP BY
                DateKey,
                ReporterCountryKey,
                PartnerCountryKey,
                CommodityKey,
                TradeFlowKey
            HAVING COUNT(*) > 1
        ) AS duplicates
    """)

    duplicate_fact_grain_mysql = cursor.fetchone()[0]

    print(
        f"Duplicate grain    : "
        f"{duplicate_fact_grain_mysql:,}"
    )


    # ========================================================
    # FOREIGN KEY VALIDATION
    # ========================================================

    print("\nChecking foreign keys...")


    # Date
    cursor.execute("""
        SELECT COUNT(*)
        FROM fact_trade f
        LEFT JOIN dim_date d
            ON f.DateKey = d.DateKey
        WHERE d.DateKey IS NULL
    """)

    orphan_dates = cursor.fetchone()[0]


    # Reporter country
    cursor.execute("""
        SELECT COUNT(*)
        FROM fact_trade f
        LEFT JOIN dim_country c
            ON f.ReporterCountryKey = c.CountryKey
        WHERE c.CountryKey IS NULL
    """)

    orphan_reporter = cursor.fetchone()[0]


    # Partner country
    cursor.execute("""
        SELECT COUNT(*)
        FROM fact_trade f
        LEFT JOIN dim_country c
            ON f.PartnerCountryKey = c.CountryKey
        WHERE c.CountryKey IS NULL
    """)

    orphan_partner = cursor.fetchone()[0]


    # Commodity
    cursor.execute("""
        SELECT COUNT(*)
        FROM fact_trade f
        LEFT JOIN dim_commodity c
            ON f.CommodityKey = c.CommodityKey
        WHERE c.CommodityKey IS NULL
    """)

    orphan_commodity = cursor.fetchone()[0]


    # Trade flow
    cursor.execute("""
        SELECT COUNT(*)
        FROM fact_trade f
        LEFT JOIN dim_trade_flow t
            ON f.TradeFlowKey = t.TradeFlowKey
        WHERE t.TradeFlowKey IS NULL
    """)

    orphan_flow = cursor.fetchone()[0]


    print(
        f"Orphan DateKeys       : {orphan_dates}"
    )

    print(
        f"Orphan Reporter keys  : {orphan_reporter}"
    )

    print(
        f"Orphan Partner keys   : {orphan_partner}"
    )

    print(
        f"Orphan Commodity keys : {orphan_commodity}"
    )

    print(
        f"Orphan TradeFlow keys : {orphan_flow}"
    )


    # ========================================================
    # NULL VALIDATION
    # ========================================================

    cursor.execute("""
        SELECT COUNT(*)
        FROM fact_trade
        WHERE
            TradeKey IS NULL
            OR DateKey IS NULL
            OR ReporterCountryKey IS NULL
            OR PartnerCountryKey IS NULL
            OR CommodityKey IS NULL
            OR TradeFlowKey IS NULL
            OR TradeValueUSD IS NULL
    """)

    null_fact_rows = cursor.fetchone()[0]

    print(
        f"\nNULL fact rows       : "
        f"{null_fact_rows:,}"
    )


    # ========================================================
    # TRADE VALUE VALIDATION
    # ========================================================

    cursor.execute("""
        SELECT SUM(TradeValueUSD)
        FROM fact_trade
    """)

    mysql_trade_value_raw = cursor.fetchone()[0]

    if mysql_trade_value_raw is None:
        mysql_trade_value = Decimal("0.00")
    else:
        mysql_trade_value = Decimal(
            str(mysql_trade_value_raw)
        ).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )

    print("\nTrade Value Validation")

    print(
        f"MySQL TradeValueUSD : "
        f"{mysql_trade_value:,.2f}"
    )

    print(
        f"CSV TradeValueUSD   : "
        f"{source_trade_value:,.2f}"
    )

    trade_value_difference = (
        mysql_trade_value -
        source_trade_value
    )

    print(
        f"Difference           : "
        f"{trade_value_difference:,.2f}"
    )


    # ========================================================
    # DATE VALIDATION
    # ========================================================

    cursor.execute("""
        SELECT
            MIN(DateKey),
            MAX(DateKey),
            COUNT(DISTINCT DateKey)
        FROM fact_trade
    """)

    min_date, max_date, unique_dates = cursor.fetchone()

    print("\nDate Validation")

    print(
        f"Minimum DateKey     : "
        f"{min_date}"
    )

    print(
        f"Maximum DateKey     : "
        f"{max_date}"
    )

    print(
        f"Unique DateKeys     : "
        f"{unique_dates}"
    )


    # ========================================================
    # FACT COVERAGE
    # ========================================================

    cursor.execute("""
        SELECT COUNT(DISTINCT ReporterCountryKey)
        FROM fact_trade
    """)

    reporters_used = cursor.fetchone()[0]


    cursor.execute("""
        SELECT COUNT(DISTINCT PartnerCountryKey)
        FROM fact_trade
    """)

    partners_used = cursor.fetchone()[0]


    cursor.execute("""
        SELECT COUNT(DISTINCT CommodityKey)
        FROM fact_trade
    """)

    commodities_used = cursor.fetchone()[0]


    cursor.execute("""
        SELECT COUNT(DISTINCT TradeFlowKey)
        FROM fact_trade
    """)

    flows_used = cursor.fetchone()[0]


    print("\nFact Coverage")

    print(
        f"Reporter countries : "
        f"{reporters_used}"
    )

    print(
        f"Partner countries  : "
        f"{partners_used}"
    )

    print(
        f"Commodities        : "
        f"{commodities_used}"
    )

    print(
        f"Trade flows        : "
        f"{flows_used}"
    )


    # ========================================================
    # FINAL VALIDATION
    # ========================================================

    print("\n" + "=" * 70)
    print("FINAL VALIDATION")
    print("=" * 70)


    checks = {

        "DimCommodity rows":
            mysql_commodity_rows == 15,

        "DimTradeFlow rows":
            mysql_flow_rows == 2,

        "FactTrade rows":
            mysql_fact_rows == 1719,

        "Unique TradeKeys":
            unique_trade_keys == 1719,

        "Duplicate fact grain":
            duplicate_fact_grain_mysql == 0,

        "Orphan DateKeys":
            orphan_dates == 0,

        "Orphan Reporter keys":
            orphan_reporter == 0,

        "Orphan Partner keys":
            orphan_partner == 0,

        "Orphan Commodity keys":
            orphan_commodity == 0,

        "Orphan TradeFlow keys":
            orphan_flow == 0,

        "NULL fact rows":
            null_fact_rows == 0,

        "Trade value match":
            trade_value_difference == Decimal("0.00"),

        "Correct minimum DateKey":
            min_date == 20220101,

        "Correct maximum DateKey":
            max_date == 20250101,

        "Correct unique dates":
            unique_dates == 4,

        "Reporter countries":
            reporters_used == 1,

        "Partner countries":
            partners_used == 15,

        "Commodities":
            commodities_used == 15,

        "Trade flows":
            flows_used == 2
    }


    all_pass = True

    for check_name, result in checks.items():

        status = "PASS" if result else "FAIL"

        print(
            f"{check_name:<35}: {status}"
        )

        if not result:
            all_pass = False


    # ========================================================
    # COMMIT / ROLLBACK
    # ========================================================

    print("\n" + "=" * 70)

    if all_pass:

        conn.commit()

        print(
            "All validation checks passed."
        )

        print(
            "Transaction committed successfully."
        )

        print(
            "STATUS: PASS"
        )

    else:

        conn.rollback()

        print(
            "One or more validation checks failed."
        )

        print(
            "Transaction rolled back."
        )

        print(
            "STATUS: FAIL"
        )

    print("=" * 70)


except Exception as e:

    # --------------------------------------------------------
    # Any unexpected error causes complete rollback.
    # --------------------------------------------------------

    print("\n" + "=" * 70)
    print("ERROR DURING TRADE LOAD")
    print("=" * 70)

    print(type(e).__name__)
    print(str(e))

    print("\nRolling back transaction...")

    conn.rollback()

    print("Rollback completed.")

    print("=" * 70)

    raise


finally:

    cursor.close()
    conn.close()

    print("\nMySQL connection closed.")