
import numpy as np


def calculate_effective_rainfall(
    rainfall,
    etc=None,
    rainfall_efficiency=0.8,
    minimum_rainfall=5.0
):
    """
    Calculate effective rainfall.

    Uses the same simplified rainfall method as
    the existing project dataset builder.

    Inputs:
        rainfall: Daily rainfall in mm.
        etc: Optional daily crop ET in mm.
        rainfall_efficiency: Effective rainfall fraction.
        minimum_rainfall: Rainfall threshold in mm.

    Returns:
        Effective rainfall in mm.
    """

    rainfall = np.asarray(rainfall, dtype=float)

    if np.any(~np.isfinite(rainfall)):
        raise ValueError("Rainfall must be finite.")

    if np.any(rainfall < 0):
        raise ValueError("Rainfall cannot be negative.")

    if not 0 <= rainfall_efficiency <= 1:
        raise ValueError("Invalid rainfall efficiency.")

    if minimum_rainfall < 0:
        raise ValueError("Rainfall threshold cannot be negative.")

    effective = np.where(
        rainfall > minimum_rainfall,
        rainfall * rainfall_efficiency,
        0.0
    )

    if etc is not None:
        etc = np.asarray(etc, dtype=float)

        if len(etc) != len(effective):
            raise ValueError("Rainfall and ETc lengths differ.")

        if np.any(~np.isfinite(etc)) or np.any(etc < 0):
            raise ValueError("Invalid ETc values.")

        effective = np.minimum(effective, etc)

    return effective
