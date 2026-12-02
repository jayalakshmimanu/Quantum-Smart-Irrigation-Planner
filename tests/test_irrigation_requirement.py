from agricultural_engine.irrigation_requirement import (
    calculate_gross_irrigation,
    calculate_water_volume,
    calculate_irrigation_requirements,
)


def main():

    print("\nIRRIGATION REQUIREMENT TEST")

    # Example field parameters
    efficiency = 0.60
    field_area = 1.0

    print("\nTEST 1: SINGLE IRRIGATION VALUE")

    net_irrigation = 18.0

    result = calculate_irrigation_requirements(
        net_irrigation_mm=net_irrigation,
        application_efficiency=efficiency,
        field_area_ha=field_area
    )

    for key, value in result.items():
        print(f"{key}: {value}")

    print("\nTEST 2: DAILY IRRIGATION VALUES")

    daily_net_irrigation = [18.0, 0.0, 0.0, 0.0, 15.0]

    daily_result = calculate_irrigation_requirements(
        net_irrigation_mm=daily_net_irrigation,
        application_efficiency=efficiency,
        field_area_ha=field_area
    )

    for key, value in daily_result.items():
        print(f"{key}: {value}")

    print("\nTEST 3: DIRECT FUNCTION CHECK")

    gross = calculate_gross_irrigation(
        18.0,
        efficiency
    )

    volume = calculate_water_volume(
        gross,
        field_area
    )

    print("Gross irrigation depth:", gross, "mm")
    print("Gross water volume:", volume, "m3")

    print("\nIRRIGATION REQUIREMENT TEST COMPLETED")


if __name__ == "__main__":
    main()
