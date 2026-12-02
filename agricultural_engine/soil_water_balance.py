
import numpy as np
import pandas as pd

def calculate_total_available_water(
    available_water_mm_per_m,
    root_depth_m
):
    """Calculate total available water (TAW) in the root zone."""

    if not np.isfinite(available_water_mm_per_m):
        raise ValueError("Available water must be finite.")

    if not np.isfinite(root_depth_m):
        raise ValueError("Root depth must be finite.")

    if available_water_mm_per_m <= 0:
        raise ValueError("Available water must be positive.")

    if root_depth_m <= 0:
        raise ValueError("Root depth must be positive.")

    return float(available_water_mm_per_m * root_depth_m)

def calculate_readily_available_water(
    total_available_water_mm,
    depletion_fraction
):
    """Calculate readily available water (RAW)."""

    if not np.isfinite(total_available_water_mm):
        raise ValueError("TAW must be finite.")

    if total_available_water_mm < 0:
        raise ValueError("TAW cannot be negative.")

    if not np.isfinite(depletion_fraction):
        raise ValueError("Depletion fraction must be finite.")

    if not 0 <= depletion_fraction <= 1:
        raise ValueError(
            "Depletion fraction must be between 0 and 1."
        )

    return float(total_available_water_mm * depletion_fraction)

def calculate_initial_depletion(
    field_capacity_vol,
    initial_moisture_vwc,
    root_depth_m,
    total_available_water_mm
):
    """
    Estimate initial root-zone depletion from volumetric
    soil moisture.

    Moisture values must be fractions, not percentages.

    Example:
        0.23 means 23% volumetric water content.
    """

    if not 0 < field_capacity_vol <= 0.8:
        raise ValueError(
            "Field capacity must be greater than 0 and at most 0.8."
        )

    if not 0 <= initial_moisture_vwc <= 0.8:
        raise ValueError(
            "Initial soil moisture must be between 0 and 0.8."
        )

    if root_depth_m <= 0:
        raise ValueError("Root depth must be positive.")

    # Water deficit relative to field capacity.
    depletion = (
        max(0.0, field_capacity_vol - initial_moisture_vwc)
        * root_depth_m
        * 1000.0
    )

    # Depletion cannot exceed total available water.
    return float(
        min(depletion, total_available_water_mm)
    )

def simulate_soil_water_balance(
    etc_values,
    effective_rainfall,
    available_water_mm_per_m,
    root_depth_m,
    depletion_fraction,
    field_capacity_vol=None,
    initial_moisture_vwc=None,
    assume_irrigation_applied=True
):
    """
    Simulate daily root-zone water depletion.

    Parameters
    ----------
    etc_values:
        Daily crop evapotranspiration in mm.

    effective_rainfall:
        Daily effective rainfall in mm.

    available_water_mm_per_m:
        Available water capacity of soil in mm per metre.

    root_depth_m:
        Fixed root depth in metres, or a sequence containing
        one daily root depth value per day.

    depletion_fraction:
        Crop depletion fraction (p) used to calculate RAW.

    field_capacity_vol:
        Soil field capacity as a volumetric fraction.
        Required when initial_moisture_vwc is supplied.

    initial_moisture_vwc:
        Initial measured soil moisture as a volumetric fraction.
        Example: 0.18 means 18%.

    assume_irrigation_applied:
        True:
            Assume recommended irrigation is applied immediately
            and refill the root zone to field capacity.

        False:
            Calculate irrigation recommendations but do not
            reset soil depletion.

    Root growth assumption
    ----------------------
    If root depth increases during the simulation, newly explored
    soil is assumed to be at field capacity. This is a provisional
    assumption, not a measured soil profile.

    Important
    ---------
    This is a simplified root-zone model for non-paddy conditions.
    Flooded rice requires a separate water-balance model.
    """

    etc = np.asarray(etc_values, dtype=float)
    rainfall = np.asarray(effective_rainfall, dtype=float)

    if etc.ndim != 1 or rainfall.ndim != 1:
        raise ValueError("ETc and rainfall must be one-dimensional.")

    if len(etc) != len(rainfall):
        raise ValueError("ETc and rainfall lengths differ.")

    if len(etc) == 0:
        raise ValueError("Input arrays cannot be empty.")

    if (
        np.any(~np.isfinite(etc))
        or np.any(~np.isfinite(rainfall))
    ):
        raise ValueError("ETc and rainfall must contain finite values.")

    if np.any(etc < 0) or np.any(rainfall < 0):
        raise ValueError("ETc and rainfall cannot be negative.")

    if not isinstance(assume_irrigation_applied, (bool, np.bool_)):
        raise ValueError(
            "assume_irrigation_applied must be True or False."
        )

    # Support either fixed or daily changing root depth.
    if np.isscalar(root_depth_m):
        root_depths = np.full(
            len(etc),
            float(root_depth_m),
            dtype=float
        )
    else:
        root_depths = np.asarray(root_depth_m, dtype=float)

    if root_depths.ndim != 1 or len(root_depths) != len(etc):
        raise ValueError(
            "Root depth sequence must contain one value per day."
        )

    if (
        np.any(~np.isfinite(root_depths))
        or np.any(root_depths <= 0)
    ):
        raise ValueError(
            "All root depths must be finite and positive."
        )

    if available_water_mm_per_m <= 0:
        raise ValueError("Available water must be positive.")

    if not 0 <= depletion_fraction <= 1:
        raise ValueError(
            "Depletion fraction must be between 0 and 1."
        )

    # Initial soil moisture handling.
    if initial_moisture_vwc is not None:
        if field_capacity_vol is None:
            raise ValueError(
                "Field capacity is required when initial "
                "soil moisture is provided."
            )

        initial_taw = calculate_total_available_water(
            available_water_mm_per_m,
            root_depths[0]
        )

        depletion = calculate_initial_depletion(
            field_capacity_vol,
            initial_moisture_vwc,
            root_depths[0],
            initial_taw
        )

    else:
        # Backward-compatible assumption:
        # soil initially starts at field capacity.
        depletion = 0.0

    results = []

    for day, (daily_etc, daily_rain, daily_root_depth) in enumerate(
        zip(etc, rainfall, root_depths),
        start=1
    ):

        taw = calculate_total_available_water(
            available_water_mm_per_m,
            daily_root_depth
        )

        raw = calculate_readily_available_water(
            taw,
            depletion_fraction
        )

        # Keep depletion within the current root-zone capacity.
        # Additional root growth assumes newly explored soil
        # starts at field capacity.
        depletion = min(depletion, taw)

        # Update water balance.
        depletion += daily_etc - daily_rain

        # Excess rainfall above the available soil-water deficit
        # is assumed to drain away.
        depletion = max(0.0, depletion)

        # Water deficit beyond TAW represents unmet demand.
        unmet_demand = max(0.0, depletion - taw)

        depletion = min(depletion, taw)

        depletion_before_irrigation = depletion

        # Irrigation recommendation.
        irrigation_net = 0.0
        irrigation_triggered = False

        if (
            (raw > 0 and depletion >= raw)
            or (raw == 0 and depletion > 0)
        ):
            irrigation_triggered = True
            irrigation_net = depletion

        # Only reset depletion when irrigation is assumed
        # to have actually been applied.
        if irrigation_triggered and assume_irrigation_applied:
            depletion = 0.0

        results.append({
            "day": day,
            "root_depth_m": float(daily_root_depth),
            "taw_mm": taw,
            "raw_mm": raw,
            "etc_mm": float(daily_etc),
            "effective_rainfall_mm": float(daily_rain),
            "depletion_before_irrigation_mm":
                float(depletion_before_irrigation),
            "soil_depletion_mm": float(depletion),
            "irrigation_triggered": irrigation_triggered,
            "irrigation_net_mm": float(irrigation_net),
            "irrigation_assumed_applied":
                bool(irrigation_triggered and assume_irrigation_applied),
            "unmet_demand_mm": float(unmet_demand)
        })

    return pd.DataFrame(results)