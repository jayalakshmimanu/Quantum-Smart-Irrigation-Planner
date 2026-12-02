
from agricultural_engine.crop_parameters import get_soil

from agricultural_engine.soil_moisture import (
    get_moisture_input,
    create_moisture_reading,
    estimate_root_zone_moisture,
    validate_reading_freshness,
)


soil = get_soil("Sandy Loam")


# TEST 1: Manual farmer input
manual_reading = get_moisture_input(
    mode="manual",
    value=15,
    unit="percent",
    soil=soil
)

print("\nTEST 1: MANUAL SOIL MOISTURE")
print(manual_reading)


# TEST 2: Single IoT sensor input
sensor_reading = get_moisture_input(
    mode="sensor",
    value=0.18,
    unit="fraction",
    soil=soil,
    sensor_id="SENSOR_001",
    depth_cm=30
)

print("\nTEST 2: SINGLE IOT SENSOR")
print(sensor_reading)


# TEST 3: Multiple IoT sensors at different depths
readings = [
    create_moisture_reading(
        value=20,
        unit="percent",
        source="sensor",
        timestamp="2021-01-01T06:00:00+05:30",
        sensor_id="SENSOR_005",
        depth_cm=5
    ),
    create_moisture_reading(
        value=18,
        unit="percent",
        source="sensor",
        timestamp="2021-01-01T06:00:00+05:30",
        sensor_id="SENSOR_015",
        depth_cm=15
    ),
    create_moisture_reading(
        value=16,
        unit="percent",
        source="sensor",
        timestamp="2021-01-01T06:00:00+05:30",
        sensor_id="SENSOR_025",
        depth_cm=25
    ),
]

profile = estimate_root_zone_moisture(
    readings=readings,
    root_depth_m=0.30,
    reference_time="2021-01-01T07:00:00+05:30"
)

print("\nTEST 3: MULTI-DEPTH SOIL MOISTURE")
print(profile)


# TEST 4: Sensor freshness validation
freshness = validate_reading_freshness(
    readings[0],
    reference_time="2021-01-01T07:00:00+05:30",
    max_age_hours=24
)

print("\nTEST 4: SENSOR FRESHNESS")
print(freshness)


# TEST 5: Reject sensor outside the current root zone
try:
    estimate_root_zone_moisture(
        readings=[
            create_moisture_reading(
                value=18,
                unit="percent",
                source="sensor",
                timestamp="2021-01-01T06:00:00+05:30",
                sensor_id="SENSOR_030",
                depth_cm=30
            )
        ],
        root_depth_m=0.10,
        reference_time="2021-01-01T07:00:00+05:30"
    )

except ValueError as error:
    print("\nTEST 5: ROOT-ZONE VALIDATION")
    print("Expected validation error:", error)


print("\nALL SOIL MOISTURE TESTS COMPLETED")
