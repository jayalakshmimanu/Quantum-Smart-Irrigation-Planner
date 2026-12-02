
import numpy as np


def calculate_crop_coefficient(crop, days=None):
    """
    Calculate daily Kc values using crop growth stages.

    Growth stages:
    1. Initial
    2. Development
    3. Mid-season
    4. Late-season
    """

    initial = int(crop["len_ini_d"])
    development = int(crop["len_dev_d"])
    mid = int(crop["len_mid_d"])
    late = int(crop["len_late_d"])

    total_days = initial + development + mid + late

    if days is None:
        days = total_days

    if days <= 0:
        raise ValueError("Days must be positive.")

    if days > total_days:
        raise ValueError(
            "Requested days exceed crop duration."
        )

    kc_ini = float(crop["kc_ini"])
    kc_mid = float(crop["kc_mid"])
    kc_end = float(crop["kc_end"])

    kc_values = []
    stages = []

    for day in range(days):

        if day < initial:
            kc = kc_ini
            stage = "initial"

        elif day < initial + development:
            progress = (
                day - initial
            ) / development

            kc = (
                kc_ini +
                (kc_mid - kc_ini) * progress
            )

            stage = "development"

        elif day < initial + development + mid:
            kc = kc_mid
            stage = "mid"

        else:
            progress = (
                day - initial - development - mid
            ) / late

            kc = (
                kc_mid +
                (kc_end - kc_mid) * progress
            )

            stage = "late"

        kc_values.append(kc)
        stages.append(stage)

    return np.array(kc_values), np.array(stages)
