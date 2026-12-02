import numpy as np

def _validate_non_negative_values(values, name):
    """Validate finite, non-negative numeric values."""

    array = np.asarray(values, dtype=float)

    if np.any(~np.isfinite(array)):
        raise ValueError(f"{name} must contain finite values.")

    if np.any(array < 0):
        raise ValueError(f"{name} cannot contain negative values.")

    return array


def calculate_gross_irrigation(
    net_irrigation_mm,
    application_efficiency
):
    """
    Calculate gross irrigation depth.

    Gross irrigation = Net irrigation / Application efficiency
    """

    net = _validate_non_negative_values(
        net_irrigation_mm,
        "Net irrigation"
    )

    if not np.isfinite(application_efficiency):
        raise ValueError("Application efficiency must be finite.")

    if not 0 < application_efficiency <= 1:
        raise ValueError(
            "Application efficiency must be greater than 0 and at most 1."
        )

    return net / application_efficiency


def calculate_water_volume(
    irrigation_depth_mm,
    field_area_ha
):
    """
    Convert irrigation depth into water volume in cubic metres.

    1 mm of water over 1 hectare = 10 cubic metres.
    """

    depth = _validate_non_negative_values(
        irrigation_depth_mm,
        "Irrigation depth"
    )

    if not np.isfinite(field_area_ha):
        raise ValueError("Field area must be finite.")

    if field_area_ha <= 0:
        raise ValueError("Field area must be positive.")

    return depth * field_area_ha * 10.0


def calculate_irrigation_requirements(
    net_irrigation_mm,
    application_efficiency,
    field_area_ha=1.0
):
    """
    Calculate net and gross irrigation depths and volumes.

    Supports:
        - A single irrigation depth.
        - A list or NumPy array of daily irrigation depths.

    Returns:
        Dictionary containing irrigation depths in mm
        and water volumes in cubic metres.
    """

    net_mm = _validate_non_negative_values(
        net_irrigation_mm,
        "Net irrigation"
    )

    gross_mm = calculate_gross_irrigation(
        net_mm,
        application_efficiency
    )

    net_m3 = calculate_water_volume(
        net_mm,
        field_area_ha
    )

    gross_m3 = calculate_water_volume(
        gross_mm,
        field_area_ha
    )

    return {
        "net_irrigation_mm": net_mm,
        "gross_irrigation_mm": gross_mm,
        "net_irrigation_m3": net_m3,
        "gross_irrigation_m3": gross_m3
    }
