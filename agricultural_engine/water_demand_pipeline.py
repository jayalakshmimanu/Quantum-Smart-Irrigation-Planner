from pathlib import Path
import argparse

import numpy as np
import pandas as pd

from agricultural_engine.crop_parameters import (
    get_crop,
    get_soil,
    get_efficiency,
)

from agricultural_engine.crop_coefficient import (
    calculate_crop_coefficient,
)

from agricultural_engine.evapotranspiration import (
    calculate_crop_et,
)

from agricultural_engine.effective_rainfall import (
    calculate_effective_rainfall,
)

from agricultural_engine.soil_moisture import (
    create_moisture_reading,
    get_moisture_input,
    estimate_root_zone_moisture,
    validate_moisture_against_soil,
)

from agricultural_engine.crop_growth_monitor import (
    get_crop_growth_state,
)

from agricultural_engine.weather_service import (
    get_weather_for_period,
)

from agricultural_engine.soil_water_balance import (
    simulate_soil_water_balance,
)

from agricultural_engine.irrigation_requirement import (
    calculate_irrigation_requirements,
)


# =====================================================
# 1. PROJECT PATHS
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "outputs" / "water_demand"


# =====================================================
# 2. LOCATION AND SOIL VALIDATION
# =====================================================

def get_location_soil(location):
    """
    Get representative soil type for an Indian location.
    """

    mapping_path = (
        DATA_DIR
        / "reference"
        / "location_soil_group_mapping.csv"
    )

    if not mapping_path.exists():
        raise FileNotFoundError(
            f"Soil mapping file not found: {mapping_path}"
        )

    mapping = pd.read_csv(mapping_path)

    required_columns = {
        "location",
        "representative_soil_group",
    }

    if not required_columns.issubset(mapping.columns):
        raise ValueError(
            "Location soil mapping file is missing required columns."
        )

    result = mapping[
        mapping["location"].astype(str).str.casefold()
        == location.strip().casefold()
    ]

    if result.empty:
        raise ValueError(
            f"No soil mapping found for {location}"
        )

    return result.iloc[0]["representative_soil_group"]


def validate_location(location):
    """
    Validate that the selected location belongs to India.
    """

    locations_path = DATA_DIR / "locations.csv"

    if not locations_path.exists():
        raise FileNotFoundError(
            f"Locations file not found: {locations_path}"
        )

    locations = pd.read_csv(locations_path)

    required_columns = {
        "location",
        "state",
        "country",
    }

    if not required_columns.issubset(locations.columns):
        raise ValueError(
            "Locations file is missing required columns."
        )

    result = locations[
        locations["location"].astype(str).str.casefold()
        == location.strip().casefold()
    ]

    if result.empty:
        raise ValueError(
            f"Unknown location: {location}"
        )

    if str(result.iloc[0]["country"]).casefold() != "india":
        raise ValueError(
            "Only Indian locations are supported."
        )

    return result.iloc[0]


# =====================================================
# 3. MAIN AGRICULTURAL WATER DEMAND PIPELINE
# =====================================================

def run_water_demand(
    location,
    crop_name,
    planting_date,
    soil_type=None,
    irrigation_method="Surface/Canal",
    field_area_ha=1.0,

    # Single moisture input
    soil_moisture_value=None,
    soil_moisture_unit="percent",
    soil_moisture_source="manual",
    soil_moisture_timestamp=None,
    sensor_id=None,
    sensor_depth_cm=None,

    # Irrigation simulation
    assume_irrigation_applied=True,

    # Multiple sensor inputs
    soil_moisture_readings=None,
    soil_moisture_reference_time=None,
):
    """
    Execute the agricultural water-demand pipeline.

    Supports:
        1. Historical weather data.
        2. Daily crop coefficient.
        3. Daily crop growth and root depth.
        4. Manual soil-moisture readings.
        5. Single sensor readings.
        6. Multiple sensor readings.
        7. Root-zone moisture estimation.
        8. Soil-water balance.
        9. Net and gross irrigation calculations.
        10. Daily and weekly output files.

    Important:
        This pipeline currently supports non-paddy crops.
        Flooded rice requires a separate paddy-water model.
    """

    # -------------------------------------------------
    # 3.1 VALIDATE BASIC INPUTS
    # -------------------------------------------------

    if not np.isfinite(field_area_ha) or field_area_ha <= 0:
        raise ValueError(
            "Field area must be positive and finite."
        )

    planting_date = pd.to_datetime(
        planting_date,
        errors="raise"
    ).normalize()

    if soil_moisture_value is not None:
        if not np.isfinite(soil_moisture_value):
            raise ValueError(
                "Soil moisture must be a finite number."
            )

    if soil_moisture_readings is not None:
        if len(soil_moisture_readings) == 0:
            raise ValueError(
                "At least one sensor reading is required."
            )

    crop = get_crop(crop_name)

    # -------------------------------------------------
    # 3.2 RICE/PADDY MODEL SEPARATION
    # -------------------------------------------------

    if crop_name.strip().casefold() in {
        "rice",
        "paddy",
    }:

        raise NotImplementedError(
            "Rice/paddy is not yet supported by this "
            "root-zone water balance pipeline. "
            "A separate paddy-water model is required."
        )

    location_info = validate_location(location)

    if soil_type is None:
        soil_type = get_location_soil(location)

    soil = get_soil(soil_type)

    efficiency = get_efficiency(irrigation_method)

    # -------------------------------------------------
    # 4. CALCULATE CROP DURATION
    # -------------------------------------------------

    duration = sum([
        int(crop["len_ini_d"]),
        int(crop["len_dev_d"]),
        int(crop["len_mid_d"]),
        int(crop["len_late_d"]),
    ])

    if duration <= 0:
        raise ValueError(
            "Crop duration must be positive."
        )

    end_date = planting_date + pd.Timedelta(
        days=duration - 1
    )

    # -------------------------------------------------
    # 5. LOAD HISTORICAL WEATHER
    # -------------------------------------------------

    weather = get_weather_for_period(
        location=location,
        start_date=planting_date,
        end_date=end_date,
    )

    weather = weather.sort_values(
        "date"
    ).reset_index(drop=True)

    if len(weather) != duration:
        raise ValueError(
            f"Expected {duration} daily weather records, "
            f"found {len(weather)}."
        )

    # Validate important weather values.

    for column in ["et0_mm", "rain_mm"]:

        if column not in weather.columns:
            raise ValueError(
                f"Weather data is missing {column}."
            )

        if weather[column].isna().any():
            raise ValueError(
                f"Missing values found in {column}."
            )

        if (weather[column] < 0).any():
            raise ValueError(
                f"Negative values found in {column}."
            )

    # -------------------------------------------------
    # 6. CALCULATE CROP COEFFICIENT AND ETc
    # -------------------------------------------------

    kc_values, stages = calculate_crop_coefficient(
        crop,
        duration
    )

    weather["kc"] = kc_values
    weather["stage"] = stages

    weather["etc_mm"] = calculate_crop_et(
        weather["et0_mm"].to_numpy(),
        weather["kc"].to_numpy()
    )

    # -------------------------------------------------
    # 7. CALCULATE EFFECTIVE RAINFALL
    # -------------------------------------------------

    weather["eff_rain_mm"] = calculate_effective_rainfall(
        weather["rain_mm"].to_numpy(),
        weather["etc_mm"].to_numpy()
    )

    # -------------------------------------------------
    # 8. CALCULATE CROP GROWTH AND ROOT DEPTH
    # -------------------------------------------------

    growth_states = [

        get_crop_growth_state(
            crop=crop,
            planting_date=planting_date,
            observation_date=observation_date,
        )

        for observation_date in weather["date"]
    ]

    growth = pd.DataFrame(growth_states)

    weather["growth_stage"] = (
        growth["growth_stage"].to_numpy()
    )

    weather["crop_age_days"] = (
        growth["crop_age_days"].to_numpy()
    )

    weather["root_depth_m"] = (
        growth["root_depth_m"].to_numpy()
    )

    # -------------------------------------------------
    # 9. PROCESS INITIAL SOIL MOISTURE
    # -------------------------------------------------

    moisture_reading = None
    moisture_profile = None
    moisture_source_used = None
    moisture_percent = None
    initial_moisture_vwc = None

    initial_root_depth_m = float(
        weather.iloc[0]["root_depth_m"]
    )

    # -------------------------------------------------
    # OPTION A: MULTIPLE SENSOR READINGS
    # -------------------------------------------------

    if soil_moisture_readings is not None:

        if soil_moisture_value is not None:
            raise ValueError(
                "Provide either multiple sensor readings "
                "or a single moisture value, not both."
            )

        if soil_moisture_reference_time is None:
            raise ValueError(
                "A reference timestamp is required "
                "for multiple sensor readings."
            )

        moisture_profile = estimate_root_zone_moisture(
            readings=soil_moisture_readings,
            root_depth_m=initial_root_depth_m,
            reference_time=soil_moisture_reference_time,
            max_age_hours=24,
        )

        moisture_reading = validate_moisture_against_soil(
            moisture_profile,
            soil,
        )

        initial_moisture_vwc = float(
            moisture_reading["moisture_fraction"]
        )

        moisture_source_used = "multiple_sensors"

        moisture_percent = float(
            moisture_reading["moisture_percent"]
        )

    # -------------------------------------------------
    # OPTION B: MANUAL OR SINGLE SENSOR READING
    # -------------------------------------------------

    elif soil_moisture_value is not None:

        if soil_moisture_source == "sensor":

            if sensor_depth_cm is None:
                raise ValueError(
                    "Sensor depth is required for a "
                    "single sensor reading."
                )

            if not np.isfinite(sensor_depth_cm):
                raise ValueError(
                    "Sensor depth must be finite."
                )

            if sensor_depth_cm <= 0:
                raise ValueError(
                    "Sensor depth must be greater than zero."
                )

            if sensor_depth_cm > initial_root_depth_m * 100:
                raise ValueError(
                    f"Sensor depth {sensor_depth_cm} cm is "
                    f"below the initial active root zone "
                    f"({initial_root_depth_m * 100:.2f} cm). "
                    "Use a sensor inside the active root zone "
                    "or provide multiple sensor readings."
                )

        moisture_reading = get_moisture_input(
            mode=soil_moisture_source,
            value=soil_moisture_value,
            unit=soil_moisture_unit,
            soil=soil,
            timestamp=soil_moisture_timestamp,
            sensor_id=sensor_id,
            depth_cm=sensor_depth_cm,
        )

        initial_moisture_vwc = float(
            moisture_reading["moisture_fraction"]
        )

        moisture_source_used = (
            moisture_reading["source"]
        )

        moisture_percent = float(
            moisture_reading["moisture_percent"]
        )

    # -------------------------------------------------
    # OPTION C: NO MOISTURE READING
    # -------------------------------------------------

    else:

        initial_moisture_vwc = None

        moisture_source_used = (
            "assumed_field_capacity"
        )

        moisture_percent = None

    # -------------------------------------------------
    # 10. SIMULATE SOIL WATER BALANCE
    # -------------------------------------------------

    soil_balance = simulate_soil_water_balance(

        etc_values=weather[
            "etc_mm"
        ].to_numpy(),

        effective_rainfall=weather[
            "eff_rain_mm"
        ].to_numpy(),

        available_water_mm_per_m=float(
            soil["available_water_mm_per_m"]
        ),

        root_depth_m=weather[
            "root_depth_m"
        ].to_numpy(),

        depletion_fraction=float(
            crop["depletion_p"]
        ),

        field_capacity_vol=(
            float(soil["field_capacity_vol"])
            if initial_moisture_vwc is not None
            else None
        ),

        initial_moisture_vwc=initial_moisture_vwc,

        assume_irrigation_applied=assume_irrigation_applied,
    )

    # Remove duplicate columns already present in weather.

    soil_balance = soil_balance.drop(
        columns=[
            "etc_mm",
            "root_depth_m",
        ],
        errors="ignore",
    )

    # -------------------------------------------------
    # 11. COMBINE WEATHER AND SOIL WATER RESULTS
    # -------------------------------------------------

    daily = pd.concat(
        [
            weather.reset_index(drop=True),
            soil_balance.reset_index(drop=True),
        ],
        axis=1,
    )

    # Check for duplicate column names.

    if daily.columns.duplicated().any():

        duplicates = daily.columns[
            daily.columns.duplicated()
        ].tolist()

        raise ValueError(
            f"Duplicate columns found in daily output: {duplicates}"
        )

    # -------------------------------------------------
    # 12. STORE SOIL MOISTURE METADATA
    # -------------------------------------------------

    daily["initial_soil_moisture_percent"] = (
        moisture_percent
    )

    daily["soil_moisture_input_source"] = (
        moisture_source_used
    )

    # Timestamp metadata.

    if moisture_profile is not None:

        daily["soil_moisture_timestamp"] = (
            soil_moisture_reference_time
        )

    elif moisture_reading is not None:

        daily["soil_moisture_timestamp"] = (
            moisture_reading.get("timestamp")
        )

    else:

        daily["soil_moisture_timestamp"] = (
            soil_moisture_timestamp
        )

    # Multiple sensor profile metadata.

    if moisture_profile is not None:

        used_depths = [
            float(depth)
            for depth in moisture_profile[
                "sensor_depths_cm"
            ]
        ]

        used_depth_set = set(used_depths)

        used_readings = [

            reading

            for reading in soil_moisture_readings

            if float(reading["depth_cm"]) in used_depth_set
        ]

        used_sensor_ids = [
            reading["sensor_id"]
            for reading in used_readings
        ]

        daily["soil_moisture_sensor_count"] = (
            moisture_profile["sensor_count_used"]
        )

        daily["soil_moisture_sensor_id"] = (
            ", ".join(used_sensor_ids)
        )

        daily["soil_moisture_depth_cm"] = (
            ", ".join(
                str(depth)
                for depth in used_depths
            )
        )

        daily["soil_moisture_estimation_method"] = (
            moisture_profile["estimation_method"]
        )

        daily["soil_moisture_profile_extrapolation"] = (
            moisture_profile["profile_extrapolation"]
        )

    else:

        daily["soil_moisture_sensor_count"] = (
            1
            if moisture_source_used == "sensor"
            else 0
        )

        daily["soil_moisture_sensor_id"] = (
            sensor_id
            if moisture_source_used == "sensor"
            else None
        )

        daily["soil_moisture_depth_cm"] = (
            sensor_depth_cm
            if moisture_source_used == "sensor"
            else None
        )

        daily["soil_moisture_estimation_method"] = (

            "single_reading"

            if moisture_source_used in {
                "manual",
                "sensor",
            }

            else "field_capacity_assumption"
        )

        daily["soil_moisture_profile_extrapolation"] = (
            False
        )

    # -------------------------------------------------
    # 13. CALCULATE NET AND GROSS IRRIGATION
    # -------------------------------------------------

    irrigation = calculate_irrigation_requirements(

        net_irrigation_mm=daily[
            "irrigation_net_mm"
        ].to_numpy(),

        application_efficiency=efficiency,

        field_area_ha=field_area_ha,
    )

    daily["gross_irrigation_mm"] = (
        irrigation["gross_irrigation_mm"]
    )

    daily["net_irrigation_m3"] = (
        irrigation["net_irrigation_m3"]
    )

    daily["gross_irrigation_m3"] = (
        irrigation["gross_irrigation_m3"]
    )

    # -------------------------------------------------
    # 14. ADD PROJECT INFORMATION
    # -------------------------------------------------

    daily["location"] = (
        location_info["location"]
    )

    daily["state"] = (
        location_info["state"]
    )

    daily["country"] = "India"

    daily["crop"] = crop_name

    daily["planting_date"] = (
        planting_date.date()
    )

    daily["soil_type"] = soil_type

    daily["irrigation_method"] = (
        irrigation_method
    )

    daily["field_area_ha"] = (
        field_area_ha
    )

    daily["application_efficiency"] = (
        efficiency
    )

    daily["irrigation_assumption"] = (
        "applied"
        if assume_irrigation_applied
        else "recommendations_only"
    )

    # -------------------------------------------------
    # 15. GENERATE WEEKLY RESULTS
    # -------------------------------------------------

    daily["week"] = (
        (daily["date"] - planting_date).dt.days // 7
    )

    weekly = daily.groupby(
        "week",
        as_index=False,
    ).agg(

        week_start=(
            "date",
            "min",
        ),

        week_end=(
            "date",
            "max",
        ),

        stage=(
            "stage",
            lambda x: x.mode().iloc[0],
        ),

        growth_stage=(
            "growth_stage",
            lambda x: x.mode().iloc[0],
        ),

        kc_mean=(
            "kc",
            "mean",
        ),

        root_depth_mean_m=(
            "root_depth_m",
            "mean",
        ),

        et0_mm=(
            "et0_mm",
            "sum",
        ),

        etc_mm=(
            "etc_mm",
            "sum",
        ),

        rainfall_mm=(
            "rain_mm",
            "sum",
        ),

        effective_rainfall_mm=(
            "eff_rain_mm",
            "sum",
        ),

        net_irrigation_mm=(
            "irrigation_net_mm",
            "sum",
        ),

        gross_irrigation_mm=(
            "gross_irrigation_mm",
            "sum",
        ),

        net_irrigation_m3=(
            "net_irrigation_m3",
            "sum",
        ),

        gross_irrigation_m3=(
            "gross_irrigation_m3",
            "sum",
        ),

        unmet_demand_mm=(
            "unmet_demand_mm",
            "sum",
        ),

        irrigation_events=(
            "irrigation_triggered",
            "sum",
        ),
    )

    # -------------------------------------------------
    # 16. SAVE DAILY AND WEEKLY RESULTS
    # -------------------------------------------------

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    safe_crop = crop_name.replace(
        " ",
        "_",
    )

    safe_location = location.replace(
        " ",
        "_",
    )

    date_text = planting_date.strftime(
        "%Y%m%d"
    )

    filename = (
        f"{safe_location}_{safe_crop}_{date_text}"
    )

    daily_path = (
        OUTPUT_DIR / f"{filename}_daily.csv"
    )

    weekly_path = (
        OUTPUT_DIR / f"{filename}_weekly.csv"
    )

    # -------------------------------------------------
    # 16. SAVE DAILY AND WEEKLY RESULTS
    # -------------------------------------------------

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    safe_crop = crop_name.replace(" ", "_")
    safe_location = location.replace(" ", "_")
    date_text = planting_date.strftime("%Y%m%d")

    filename = f"{safe_location}_{safe_crop}_{date_text}"

    daily_path = OUTPUT_DIR / f"{filename}_daily.csv"
    weekly_path = OUTPUT_DIR / f"{filename}_weekly.csv"

    # Create a separate export copy. The original daily
    # DataFrame keeps full precision for calculations.
    daily_export = daily.copy()

    # Round numerical columns to 2 decimal places.
    daily_numeric_columns = daily_export.select_dtypes(
        include=[np.number]
    ).columns

    daily_export[daily_numeric_columns] = daily_export[
        daily_numeric_columns
    ].round(2)

    # Retain useful precision for selected measurements.
    precision_columns = {
        "root_depth_m": 3,
        "kc": 3,
        "tmax_c": 1,
        "tmin_c": 1,
    }

    for column, decimals in precision_columns.items():
        if column in daily_export.columns:
            daily_export[column] = daily[column].round(decimals)

    # Save the rounded daily export.
    daily_export.to_csv(
        daily_path,
        index=False,
        float_format="%.2f",
    )

    # Round weekly numerical values to 2 decimal places.
    weekly_numeric_columns = weekly.select_dtypes(
        include=[np.number]
    ).columns

    weekly[weekly_numeric_columns] = weekly[
        weekly_numeric_columns
    ].round(2)

    weekly.to_csv(
        weekly_path,
        index=False,
        float_format="%.2f",
    )

    # -------------------------------------------------
    # 17. DISPLAY FINAL SUMMARY
    # -------------------------------------------------

    print("\nAGRICULTURAL WATER DEMAND COMPLETED")
    print("-----------------------------------")

    print(f"Location: {location}")
    print(f"Crop: {crop_name}")
    print(f"Soil: {soil_type}")
    print(f"Irrigation: {irrigation_method}")
    print(f"Field area: {field_area_ha} hectares")
    print(f"Crop duration: {duration} days")

    # Soil moisture information.
    print("\nSOIL MOISTURE INPUT")
    print(f"Input source: {moisture_source_used}")

    if moisture_profile is not None:
        print(
            f"Sensors used: "
            f"{moisture_profile['sensor_count_used']}"
        )
        print(
            f"Sensor depths: "
            f"{moisture_profile['sensor_depths_cm']} cm"
        )
        print(
            f"Estimation method: "
            f"{moisture_profile['estimation_method']}"
        )
        print(
            f"Profile extrapolation: "
            f"{moisture_profile['profile_extrapolation']}"
        )

    if moisture_percent is not None:
        print(f"Initial moisture: {moisture_percent:.2f}%")
    else:
        print("Initial moisture: Assumed at field capacity")

    # Total results.
    print("\nTOTAL RESULTS")
    print(f"ETc: {daily['etc_mm'].sum():.2f} mm")
    print(
        f"Net irrigation recommendation: "
        f"{daily['irrigation_net_mm'].sum():.2f} mm"
    )
    print(
        f"Gross irrigation: "
        f"{daily['gross_irrigation_mm'].sum():.2f} mm"
    )
    print(
        f"Gross water volume: "
        f"{daily['gross_irrigation_m3'].sum():.2f} m3"
    )
    print(
        f"Unmet demand: "
        f"{daily['unmet_demand_mm'].sum():.2f} mm"
    )
    print(
        "Irrigation assumption:",
        "Applied immediately in simulation"
        if assume_irrigation_applied
        else "Recommendations only; irrigation not applied",
    )

    # Output paths.
    print("\nOUTPUT FILES")
    print(daily_path)
    print(weekly_path)

    return daily, weekly


# =====================================================
# 18. COMMAND-LINE INTERFACE
# =====================================================

if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="QSIP Agricultural Water Demand Engine"
    )

    # General inputs.

    parser.add_argument(
        "--location",
        default="Tirupati",
    )

    parser.add_argument(
        "--crop",
        required=True,
    )

    parser.add_argument(
        "--planting-date",
        default="2021-01-01",
    )

    parser.add_argument(
        "--soil",
        default=None,
    )

    parser.add_argument(
        "--irrigation-method",
        default="Surface/Canal",
    )

    parser.add_argument(
        "--area",
        type=float,
        default=1.0,
    )

    # Single manual or sensor reading.

    parser.add_argument(
        "--soil-moisture",
        type=float,
        default=None,
        help="Initial soil moisture reading",
    )

    parser.add_argument(
        "--moisture-unit",
        choices=[
            "percent",
            "fraction",
        ],
        default="percent",
    )

    parser.add_argument(
        "--moisture-source",
        choices=[
            "manual",
            "sensor",
        ],
        default="manual",
    )

    parser.add_argument(
        "--sensor-id",
        default=None,
    )

    parser.add_argument(
        "--sensor-depth-cm",
        type=float,
        default=None,
    )

    parser.add_argument(
        "--moisture-timestamp",
        default=None,
    )

    # Multiple sensor readings.

    parser.add_argument(
        "--sensor-readings",
        nargs=3,
        action="append",
        metavar=(
            "SENSOR_ID",
            "DEPTH_CM",
            "MOISTURE_PERCENT",
        ),
        help=(
            "Provide sensor ID, depth and moisture percentage. "
            "Repeat this argument for multiple sensors."
        ),
    )

    parser.add_argument(
        "--sensor-reference-time",
        default=None,
        help=(
            "Reference timestamp used for sensor freshness validation."
        ),
    )

    # Irrigation simulation.

    parser.add_argument(
        "--do-not-assume-irrigation-applied",
        action="store_true",
    )

    args = parser.parse_args()

    # -------------------------------------------------
    # 19. PREPARE MULTIPLE SENSOR READINGS
    # -------------------------------------------------

    sensor_readings = None

    if args.sensor_readings:

        if args.soil_moisture is not None:

            parser.error(
                "Use either --soil-moisture or "
                "--sensor-readings, not both."
            )

        if args.sensor_id is not None:

            parser.error(
                "Do not combine --sensor-id with "
                "--sensor-readings."
            )

        if args.sensor_depth_cm is not None:

            parser.error(
                "Do not combine --sensor-depth-cm with "
                "--sensor-readings."
            )

        if args.sensor_reference_time is None:

            parser.error(
                "--sensor-reference-time is required "
                "with --sensor-readings."
            )

        sensor_readings = []

        for (
            current_sensor_id,
            depth_cm,
            moisture_percent,
        ) in args.sensor_readings:

            try:

                reading = create_moisture_reading(

                    value=float(moisture_percent),

                    unit="percent",

                    source="sensor",

                    timestamp=args.sensor_reference_time,

                    sensor_id=current_sensor_id,

                    depth_cm=float(depth_cm),
                )

            except (ValueError, TypeError) as error:

                parser.error(
                    f"Invalid sensor reading: {error}"
                )

            sensor_readings.append(reading)

    # -------------------------------------------------
    # 20. RUN THE AGRICULTURAL ENGINE
    # -------------------------------------------------

    run_water_demand(

        location=args.location,

        crop_name=args.crop,

        planting_date=args.planting_date,

        soil_type=args.soil,

        irrigation_method=args.irrigation_method,

        field_area_ha=args.area,

        soil_moisture_value=args.soil_moisture,

        soil_moisture_unit=args.moisture_unit,

        soil_moisture_source=args.moisture_source,

        soil_moisture_timestamp=args.moisture_timestamp,

        sensor_id=args.sensor_id,

        sensor_depth_cm=args.sensor_depth_cm,

        soil_moisture_readings=sensor_readings,

        soil_moisture_reference_time=args.sensor_reference_time,

        assume_irrigation_applied=(
            not args.do_not_assume_irrigation_applied
        ),
    )