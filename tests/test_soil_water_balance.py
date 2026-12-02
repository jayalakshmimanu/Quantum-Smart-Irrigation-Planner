
from agricultural_engine.soil_water_balance import (
    calculate_total_available_water,
    calculate_readily_available_water,
    calculate_initial_depletion,
    simulate_soil_water_balance,
)

def main():

    print("\nSOIL WATER BALANCE TEST")

    # Sandy Loam illustrative parameters
    available_water = 120.0
    field_capacity = 0.23
    initial_moisture = 0.18
    depletion_fraction = 0.40

    # Daily root depth from crop growth
    root_depths = [
        0.30,
        0.32,
        0.34,
        0.36,
        0.38
    ]

    etc = [4.0, 4.2, 4.5, 4.3, 4.6]

    effective_rainfall = [
        1.0,
        0.5,
        0.0,
        2.0,
        0.0
    ]

    print("\nINITIAL WATER PARAMETERS")

    taw = calculate_total_available_water(
        available_water,
        root_depths[0]
    )

    raw = calculate_readily_available_water(
        taw,
        depletion_fraction
    )

    initial_depletion = calculate_initial_depletion(
        field_capacity,
        initial_moisture,
        root_depths[0],
        taw
    )

    print("TAW:", taw)
    print("RAW:", raw)
    print("Initial depletion:", initial_depletion)

    print("\nSIMULATING SOIL WATER BALANCE")

    result = simulate_soil_water_balance(
        etc_values=etc,
        effective_rainfall=effective_rainfall,
        available_water_mm_per_m=available_water,
        root_depth_m=root_depths,
        depletion_fraction=depletion_fraction,
        field_capacity_vol=field_capacity,
        initial_moisture_vwc=initial_moisture,
        assume_irrigation_applied=True
    )

    print(result.to_string(index=False))

    print("\nIRRIGATION SUMMARY")

    print(
        "Total recommended net irrigation:",
        round(result["irrigation_net_mm"].sum(), 2),
        "mm"
    )

    print(
        "Irrigation trigger days:",
        int(result["irrigation_triggered"].sum())
    )

    print(
        "Total unmet demand:",
        round(result["unmet_demand_mm"].sum(), 2),
        "mm"
    )

    print("\nSOIL WATER BALANCE TEST COMPLETED")

if __name__ == "__main__":
    main()