
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
WEATHER_FILE = PROJECT_ROOT / "data" / "weather_daily.csv"

REQUIRED_COLUMNS = [
    "location",
    "state",
    "country",
    "date",
    "et0_mm",
    "rain_mm",
    "tmax_c",
    "tmin_c",
    "weather_source",
    "weather_data_status",
]

NUMERIC_COLUMNS = [
    "et0_mm",
    "rain_mm",
    "tmax_c",
    "tmin_c",
]


def load_weather_data():
    """Load and validate historical daily weather data."""

    if not WEATHER_FILE.exists():
        raise FileNotFoundError(
            f"Weather dataset not found: {WEATHER_FILE}"
        )

    weather = pd.read_csv(WEATHER_FILE)

    missing_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column not in weather.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing weather columns: {missing_columns}"
        )

    weather = weather[REQUIRED_COLUMNS].copy()

    # Clean text fields
    text_columns = [
        "location",
        "state",
        "country",
        "weather_source",
        "weather_data_status",
    ]

    for column in text_columns:
        weather[column] = weather[column].astype("string").str.strip()

    # Convert date column
    weather["date"] = pd.to_datetime(
        weather["date"],
        errors="coerce"
    )

    if weather["date"].isna().any():
        raise ValueError("Weather dataset contains invalid dates.")

    # Convert numeric weather measurements
    for column in NUMERIC_COLUMNS:
        weather[column] = pd.to_numeric(
            weather[column],
            errors="coerce"
        )

    if weather[NUMERIC_COLUMNS].isna().any().any():
        raise ValueError(
            "Weather dataset contains missing or invalid numeric values."
        )

    # Check physical validity
    if (weather["et0_mm"] < 0).any():
        raise ValueError("ET0 cannot be negative.")

    if (weather["rain_mm"] < 0).any():
        raise ValueError("Rainfall cannot be negative.")

    if (weather["tmax_c"] < weather["tmin_c"]).any():
        raise ValueError(
            "Maximum temperature cannot be below minimum temperature."
        )

    if (weather["country"] != "India").any():
        raise ValueError(
            "This project currently accepts Indian weather records only."
        )

    # Reject duplicate location/date combinations
    duplicate_rows = weather.duplicated(
        subset=["location", "date"],
        keep=False
    )

    if duplicate_rows.any():
        raise ValueError(
            "Duplicate weather records found for the same location and date."
        )

    weather = weather.sort_values(
        ["location", "date"]
    ).reset_index(drop=True)

    return weather


def get_available_locations():
    """Return locations available in the weather dataset."""

    weather = load_weather_data()

    return sorted(weather["location"].unique().tolist())


def get_weather_for_period(
    location,
    start_date,
    end_date
):
    """
    Retrieve historical weather for a location and date range.

    Dates are inclusive.
    """

    weather = load_weather_data()

    start_date = pd.to_datetime(start_date)
    end_date = pd.to_datetime(end_date)

    if start_date > end_date:
        raise ValueError(
            "Start date cannot be later than end date."
        )

    location_data = weather[
        weather["location"].str.casefold()
        == location.strip().casefold()
    ].copy()

    if location_data.empty:
        raise ValueError(
            f"No weather data found for location: {location}"
        )

    result = location_data[
        (location_data["date"] >= start_date)
        & (location_data["date"] <= end_date)
    ].copy()

    if result.empty:
        raise ValueError(
            f"No weather records available for {location} "
            f"between {start_date.date()} and {end_date.date()}."
        )

    # Check daily date coverage
    expected_dates = pd.date_range(
        start=start_date,
        end=end_date,
        freq="D"
    )

    available_dates = pd.DatetimeIndex(result["date"])

    missing_dates = expected_dates.difference(
        available_dates
    )

    if len(missing_dates) > 0:
        missing_list = [
            date.strftime("%Y-%m-%d")
            for date in missing_dates
        ]

        raise ValueError(
            f"Missing weather records for dates: {missing_list[:10]}"
        )

    return result.reset_index(drop=True)


def get_weather_summary(location):
    """Return a summary of historical weather coverage."""

    weather = load_weather_data()

    location_data = weather[
        weather["location"].str.casefold()
        == location.strip().casefold()
    ]

    if location_data.empty:
        raise ValueError(
            f"No weather data found for location: {location}"
        )

    return {
        "location": location,
        "records": len(location_data),
        "start_date": location_data["date"].min().strftime("%Y-%m-%d"),
        "end_date": location_data["date"].max().strftime("%Y-%m-%d"),
        "average_et0_mm": float(round(
            location_data["et0_mm"].mean(), 2
        )),
        "total_rainfall_mm": float(round(
            location_data["rain_mm"].sum(), 2
        )),
        "weather_status": sorted(
            location_data["weather_data_status"].unique().tolist()
        ),
    }
