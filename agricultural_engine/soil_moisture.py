
"""
Quantum Smart Irrigation Planner
Soil Moisture Input and Validation Module.

Supports:
1. Manual farmer-entered readings.
2. IoT sensor readings.
3. Multiple sensor depths.
4. Root-zone moisture estimation.
5. Sensor reading freshness validation.

Standard internal unit:
Volumetric Water Content (VWC), expressed as m3/m3.
"""

from datetime import datetime, timezone

VALID_SOURCES = {"manual", "sensor"}


def normalize_moisture(value, unit):
    """Convert soil moisture into volumetric fraction."""

    value = float(value)

    if unit == "percent":
        moisture = value / 100.0

    elif unit == "fraction":
        moisture = value

    else:
        raise ValueError(
            "Unit must be 'percent' or 'fraction'."
        )

    if not 0 <= moisture <= 0.8:
        raise ValueError(
            "Moisture must be between 0 and 0.8 m3/m3."
        )

    return moisture


def parse_timestamp(timestamp):
    """Convert a timestamp into a timezone-aware datetime."""

    if timestamp is None:
        return datetime.now(timezone.utc)

    if isinstance(timestamp, datetime):
        reading_time = timestamp
    else:
        reading_time = datetime.fromisoformat(
            str(timestamp).replace("Z", "+00:00")
        )

    if reading_time.tzinfo is None:
        raise ValueError(
            "Timestamp must include a timezone."
        )

    return reading_time


def create_moisture_reading(
    value,
    unit,
    source,
    timestamp=None,
    sensor_id=None,
    depth_cm=None
):
    """Create a standardized soil moisture reading."""

    source = source.lower().strip()

    if source not in VALID_SOURCES:
        raise ValueError(
            "Source must be 'manual' or 'sensor'."
        )

    moisture = normalize_moisture(value, unit)

    reading_time = parse_timestamp(timestamp)

    if depth_cm is not None:
        depth_cm = float(depth_cm)

        if depth_cm <= 0:
            raise ValueError(
                "Sensor depth must be positive."
            )

    if source == "sensor":
        if not sensor_id:
            raise ValueError(
                "Sensor ID is required for sensor readings."
            )

        if depth_cm is None:
            raise ValueError(
                "Sensor depth is required for sensor readings."
            )

    return {
        "moisture_fraction": moisture,
        "moisture_percent": moisture * 100.0,
        "unit": "m3/m3",
        "source": source,
        "timestamp": reading_time.isoformat(),
        "sensor_id": sensor_id,
        "depth_cm": depth_cm
    }


def validate_moisture_against_soil(reading, soil):
    """Compare moisture with soil field capacity and wilting point."""

    moisture = reading["moisture_fraction"]

    field_capacity = float(
        soil["field_capacity_vol"]
    )

    wilting_point = float(
        soil["wilting_point_vol"]
    )

    if not 0 <= wilting_point < field_capacity <= 0.8:
        raise ValueError(
            "Invalid soil moisture reference parameters."
        )

    if moisture < wilting_point:
        status = "below_wilting_point"

    elif moisture < field_capacity:
        status = "within_available_water_range"

    elif moisture == field_capacity:
        status = "at_field_capacity"

    else:
        status = "above_field_capacity"

    result = reading.copy()

    result.update({
        "field_capacity_fraction": field_capacity,
        "wilting_point_fraction": wilting_point,
        "soil_moisture_status": status
    })

    return result


def validate_reading_freshness(
    reading,
    reference_time=None,
    max_age_hours=24
):
    """
    Validate the age of a sensor reading.

    reference_time:
        Time against which freshness is checked.
        For historical simulations, use the simulated
        observation time rather than the computer's current time.

    max_age_hours:
        Maximum allowed age of the reading.
    """

    if max_age_hours <= 0:
        raise ValueError(
            "Maximum reading age must be positive."
        )

    reading_time = parse_timestamp(
        reading["timestamp"]
    )

    if reference_time is None:
        reference_time = datetime.now(timezone.utc)
    else:
        reference_time = parse_timestamp(reference_time)

    age_seconds = (
        reference_time - reading_time
    ).total_seconds()

    if age_seconds < -300:
        raise ValueError(
            "Sensor reading timestamp is in the future."
        )

    age_hours = max(0.0, age_seconds / 3600.0)

    if age_hours > max_age_hours:
        raise ValueError(
            f"Sensor reading is stale: {age_hours:.2f} hours old. "
            f"Maximum allowed age is {max_age_hours} hours."
        )

    result = reading.copy()

    result["reading_age_hours"] = round(
        age_hours, 2
    )

    result["reading_is_fresh"] = True

    return result


def estimate_root_zone_moisture(
    readings,
    root_depth_m,
    reference_time=None,
    max_age_hours=24
):
    """
    Estimate root-zone moisture from multiple sensor readings.

    Method:
        1. Keep sensors located within the current root depth.
        2. Sort sensor readings by depth.
        3. Divide the root zone into layers using the
           midpoints between sensor depths.
        4. Calculate a depth-weighted average.

    Limitation:
        The shallowest/deepest sensor value may be extended
        to an unsampled portion of the root zone.

        This is a provisional profile approximation.
    """

    if not readings:
        raise ValueError(
            "At least one sensor reading is required."
        )

    root_depth_m = float(root_depth_m)

    if root_depth_m <= 0:
        raise ValueError(
            "Root depth must be positive."
        )

    root_depth_cm = root_depth_m * 100.0

    usable_readings = []

    for reading in readings:

        if reading["source"] != "sensor":
            raise ValueError(
                "Root-zone estimation requires sensor readings."
            )

        checked = validate_reading_freshness(
            reading,
            reference_time=reference_time,
            max_age_hours=max_age_hours
        ) if reference_time is not None else reading.copy()

        depth = checked["depth_cm"]

        if depth is None:
            continue

        # Ignore sensors below the current root zone.
        if depth <= root_depth_cm:
            usable_readings.append(checked)

    if not usable_readings:
        raise ValueError(
            f"No sensor readings are within the current "
            f"root depth of {root_depth_cm:.2f} cm."
        )

    usable_readings.sort(
        key=lambda item: item["depth_cm"]
    )

    depths = [
        item["depth_cm"]
        for item in usable_readings
    ]

    moisture_values = [
        item["moisture_fraction"]
        for item in usable_readings
    ]

    if len(set(depths)) != len(depths):
        raise ValueError(
            "Duplicate sensor depths found. "
            "Combine or resolve duplicate readings first."
        )

    # Construct layer boundaries.
    boundaries = [0.0]

    for index in range(len(depths) - 1):
        midpoint = (
            depths[index] + depths[index + 1]
        ) / 2.0

        boundaries.append(midpoint)

    boundaries.append(root_depth_cm)

    # Calculate the weighted moisture average.
    weighted_total = 0.0
    total_thickness = 0.0

    for index, moisture in enumerate(moisture_values):

        thickness = (
            boundaries[index + 1]
            - boundaries[index]
        )

        if thickness <= 0:
            continue

        weighted_total += moisture * thickness
        total_thickness += thickness

    if total_thickness <= 0:
        raise ValueError(
            "Unable to calculate root-zone moisture."
        )

    estimated_moisture = (
        weighted_total / total_thickness
    )

    return {
        "root_depth_m": root_depth_m,
        "root_depth_cm": root_depth_cm,
        "moisture_fraction": estimated_moisture,
        "moisture_percent": estimated_moisture * 100.0,
        "sensor_count_used": len(usable_readings),
        "sensor_depths_cm": depths,
        "estimation_method": "depth_weighted_layer_average",
        "profile_extrapolation": (
            depths[0] > 0
            or depths[-1] < root_depth_cm
        )
    }


def get_moisture_input(
    mode,
    value,
    unit,
    soil,
    timestamp=None,
    sensor_id=None,
    depth_cm=None
):
    """Common entry point for manual and sensor inputs."""

    reading = create_moisture_reading(
        value=value,
        unit=unit,
        source=mode,
        timestamp=timestamp,
        sensor_id=sensor_id,
        depth_cm=depth_cm
    )

    return validate_moisture_against_soil(
        reading,
        soil
    )
