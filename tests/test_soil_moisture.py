from agricultural_engine.crop_parameters import get_soil

from agricultural_engine.soil_moisture import (
    get_moisture_input
)


soil = get_soil("Sandy Loam")


# Test 1: Manual farmer input
manual_reading = get_moisture_input(
    mode="manual",
    value=15,
    unit="percent",
    soil=soil
)

print("\nMANUAL SOIL MOISTURE")
print(manual_reading)


# Test 2: IoT sensor input
sensor_reading = get_moisture_input(
    mode="sensor",
    value=0.18,
    unit="fraction",
    soil=soil,
    sensor_id="SENSOR_001",
    depth_cm=30
)

print("\nIOT SENSOR MOISTURE")
print(sensor_reading)