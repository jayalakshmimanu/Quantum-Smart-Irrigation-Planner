"""Validate and prepare India-only Quantum Smart Irrigation Planner datasets."""
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "processed_data"
REPORT_DIR = BASE_DIR / "reports"
OUTPUT_DIR.mkdir(exist_ok=True)
REPORT_DIR.mkdir(exist_ok=True)

FILES = [
    "allocation_instances.csv", "crop_reference.csv", "efficiency_reference.csv",
    "locations.csv", "soil_reference.csv", "weather_daily.csv",
    "weekly_crop_water_demand.csv",
]

data = {}
report = []
for filename in FILES:
    df = pd.read_csv(DATA_DIR / filename)
    before = len(df)
    duplicate_count = int(df.duplicated().sum())
    df = df.drop_duplicates().copy()
    data[filename] = df
    report.append({"dataset": filename, "rows": len(df), "columns": len(df.columns),
                   "duplicates_removed": before-len(df), "missing_values": int(df.isna().sum().sum())})
    print(f"{filename}: {len(df):,} rows; {df.isna().sum().sum()} missing; {duplicate_count} duplicate rows")

# Strict India-only geographical validation.
locations = data["locations.csv"]
assert locations["country"].str.casefold().eq("india").all(), "Non-India location found in locations.csv"
india_names = set(locations["location"])
for filename in ["weather_daily.csv", "weekly_crop_water_demand.csv", "allocation_instances.csv"]:
    df = data[filename]
    unknown = set(df["location"].dropna()) - india_names
    assert not unknown, f"Non-India or unmapped locations in {filename}: {sorted(unknown)}"
    if "country" in df.columns:
        assert df["country"].str.casefold().eq("india").all(), f"Non-India country value in {filename}"

# Numeric and domain checks.
checks = {
    "weather_daily.csv": {"et0_mm": lambda x: x >= 0, "rain_mm": lambda x: x >= 0},
    "weekly_crop_water_demand.csv": {"etc_mm": lambda x: x >= 0, "net_irrig_mm": lambda x: x >= 0},
    "allocation_instances.csv": {
        "demand_m3": lambda x: x >= 0, "supply_m3": lambda x: x >= 0,
        "efficiency": lambda x: x.gt(0) & x.le(1), "field_area_ha": lambda x: x > 0,
    },
}
for filename, rules in checks.items():
    df = data[filename]
    for col, rule in rules.items():
        invalid = int((~rule(pd.to_numeric(df[col], errors="coerce"))).sum())
        report.append({"dataset": filename, "check": f"valid_{col}", "invalid_values": invalid})
        assert invalid == 0, f"Invalid values in {filename}:{col} ({invalid})"

# Scenario consistency checks.
allocation = data["allocation_instances.csv"]
scenario = allocation.groupby("instance_id").agg(crop_count=("crop", "nunique"), supply_count=("supply_m3", "nunique"), location_count=("location", "nunique"))
assert (scenario["crop_count"] == 4).all(), "Every allocation scenario must contain four distinct crops"
assert (scenario["supply_count"] == 1).all(), "Supply must be constant within each scenario"
assert (scenario["location_count"] == 1).all(), "All crops in a scenario must share one location"
assert allocation["soil_assignment_status"].eq("synthetic_regional_proxy_not_field_survey").all()

# Save processed datasets and quality report.
for filename, df in data.items():
    df.to_csv(OUTPUT_DIR / filename, index=False)
report_df = pd.DataFrame(report)
report_df.to_csv(REPORT_DIR / "data_quality_report.csv", index=False)
print("\nIndia-only preprocessing passed.")
print(f"Locations: {len(locations)} | Allocation scenarios: {scenario.shape[0]} | Allocation rows: {len(allocation)}")
