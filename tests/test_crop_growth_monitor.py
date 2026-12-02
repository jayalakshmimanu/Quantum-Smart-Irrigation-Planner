
import pandas as pd

from agricultural_engine.crop_parameters import (
    get_crop
)

from agricultural_engine.crop_growth_monitor import (
    get_crop_growth_state,
    generate_growth_schedule
)


# Select Rice from the crop reference CSV.
crop = get_crop("Rice")

planting_date = "2021-01-01"


# Test 1: Initial growth stage.
initial = get_crop_growth_state(
    crop,
    planting_date,
    "2021-01-05"
)

print("\nINITIAL GROWTH")
print(initial)


# Test 2: Development stage.
development = get_crop_growth_state(
    crop,
    planting_date,
    "2021-01-20"
)

print("\nDEVELOPMENT GROWTH")
print(development)


# Test 3: Mid-season.
mid = get_crop_growth_state(
    crop,
    planting_date,
    "2021-02-05"
)

print("\nMID-SEASON GROWTH")
print(mid)


# Test 4: Generate complete crop schedule.
schedule = generate_growth_schedule(
    crop,
    planting_date
)

schedule_df = pd.DataFrame(schedule)

print("\nGROWTH STAGE SUMMARY")

print(
    schedule_df.groupby("growth_stage").agg(
        days=("crop_age_days", "count"),
        minimum_root_depth=("root_depth_m", "min"),
        maximum_root_depth=("root_depth_m", "max")
    )
)

print("\nTotal schedule records:", len(schedule_df))


# Save test output.
output_path = "outputs/water_demand/rice_growth_test.csv"

from pathlib import Path

Path(output_path).parent.mkdir(
    parents=True,
    exist_ok=True
)

schedule_df.to_csv(output_path, index=False)

print("\nSaved:", output_path)
