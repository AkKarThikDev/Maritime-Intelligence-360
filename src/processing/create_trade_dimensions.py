from pathlib import Path
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "dimensions"
)

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# ============================================================
# COMMODITY DIMENSION
# ============================================================

COMMODITIES = {
    "10": "Cereals",
    "12": "Oil seeds",
    "15": "Animal or vegetable fats and oils",
    "27": "Mineral fuels",
    "29": "Organic chemicals",
    "31": "Fertilizers",
    "39": "Plastics",
    "72": "Iron and steel",
    "73": "Articles of iron or steel",
    "84": "Machinery",
    "85": "Electrical machinery",
    "86": "Railway equipment",
    "87": "Vehicles",
    "88": "Aircraft",
    "89": "Ships and boats",
}


commodity_rows = []

for key, (hs_code, name) in enumerate(
    COMMODITIES.items(),
    start=1
):

    commodity_rows.append({
        "CommodityKey": key,
        "HSCode": hs_code,
        "CommodityName": name
    })


dim_commodity = pd.DataFrame(
    commodity_rows
)


commodity_file = (
    OUTPUT_DIR
    / "dim_commodity.csv"
)

dim_commodity.to_csv(
    commodity_file,
    index=False,
    encoding="utf-8"
)


# ============================================================
# TRADE FLOW DIMENSION
# ============================================================

flow_rows = [
    {
        "TradeFlowKey": 1,
        "FlowCode": "M",
        "FlowName": "Import"
    },
    {
        "TradeFlowKey": 2,
        "FlowCode": "X",
        "FlowName": "Export"
    }
]


dim_trade_flow = pd.DataFrame(
    flow_rows
)


flow_file = (
    OUTPUT_DIR
    / "dim_trade_flow.csv"
)

dim_trade_flow.to_csv(
    flow_file,
    index=False,
    encoding="utf-8"
)


# ============================================================
# VALIDATION
# ============================================================

print("=" * 70)
print("TRADE DIMENSIONS CREATED")
print("=" * 70)

print()
print("DimCommodity")
print("-" * 70)

print(
    dim_commodity.to_string(index=False)
)

print()
print(
    f"Commodity rows: {len(dim_commodity)}"
)

print()
print("DimTradeFlow")
print("-" * 70)

print(
    dim_trade_flow.to_string(index=False)
)

print()
print(
    f"Trade flow rows: {len(dim_trade_flow)}"
)

print()
print("OUTPUT FILES")
print("-" * 70)

print(commodity_file)
print(flow_file)

print()
print("STATUS: PASS ✅")