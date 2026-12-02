
import numpy as np
import pandas as pd


def calculate_crop_et(et0, kc):
    """
    Calculate crop evapotranspiration.

    ETc = Kc * ET0

    Inputs:
        et0: Reference evapotranspiration in mm/day.
        kc: Crop coefficient.

    Returns:
        ETc in mm/day.
    """

    et0 = np.asarray(et0, dtype=float)
    kc = np.asarray(kc, dtype=float)

    if np.any(~np.isfinite(et0)) or np.any(~np.isfinite(kc)):
        raise ValueError("ET0 and Kc must be finite.")

    if np.any(et0 < 0) or np.any(kc < 0):
        raise ValueError("ET0 and Kc cannot be negative.")

    return et0 * kc


def add_crop_et(weather, kc_values):
    """Add daily crop ET to weather data."""

    df = weather.copy()

    if len(df) != len(kc_values):
        raise ValueError("Weather and Kc lengths differ.")

    df["etc_mm"] = calculate_crop_et(
        df["et0_mm"].to_numpy(),
        kc_values
    )

    return df
