
from agricultural_engine.weather_service import (
    load_weather_data,
    get_available_locations,
    get_weather_for_period,
    get_weather_summary,
)


def main():

    print("\nLOADING WEATHER DATA")

    weather = load_weather_data()

    print("Total records:", len(weather))
    print("\nColumns:")
    print(weather.columns.tolist())

    print("\nAVAILABLE LOCATIONS")

    locations = get_available_locations()
    print(locations)

    print("\nTIRUPATI WEATHER SUMMARY")

    summary = get_weather_summary("Tirupati")
    print(summary)

    print("\nTIRUPATI WEATHER FOR FIRST FIVE DAYS")

    daily_weather = get_weather_for_period(
        location="Tirupati",
        start_date="2020-01-01",
        end_date="2020-01-05"
    )

    print(
        daily_weather[
            [
                "date",
                "et0_mm",
                "rain_mm",
                "tmax_c",
                "tmin_c",
            ]
        ].to_string(index=False)
    )

    print("\nWEATHER SERVICE TEST COMPLETED SUCCESSFULLY")


if __name__ == "__main__":
    main()
