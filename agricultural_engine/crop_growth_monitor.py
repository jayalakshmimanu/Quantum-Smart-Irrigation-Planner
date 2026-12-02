
"""
Quantum Smart Irrigation Planner
Crop Growth Monitoring Module.

Responsibilities:
1. Calculate crop age.
2. Identify the current growth stage.
3. Estimate crop root depth.
4. Generate daily crop growth schedules.

Root-depth growth is initially modelled using
a linear approximation because the current
crop_reference.csv contains maximum root depth,
not a complete root-growth curve.
"""

from datetime import date, datetime, timedelta


GROWTH_STAGES = [
    "initial",
    "development",
    "mid",
    "late"
]


def parse_date(value):
    """Convert supported date inputs into date objects."""

    if isinstance(value, datetime):
        return value.date()

    if isinstance(value, date):
        return value

    return date.fromisoformat(str(value))


def get_crop_duration(crop):
    """Calculate total crop duration in days."""

    durations = [
        int(crop["len_ini_d"]),
        int(crop["len_dev_d"]),
        int(crop["len_mid_d"]),
        int(crop["len_late_d"])
    ]

    if any(days <= 0 for days in durations):
        raise ValueError(
            "All crop growth-stage durations must be positive."
        )

    return sum(durations)


def calculate_growth_stage(crop, crop_age_days):
    """
    Identify the crop growth stage.

    Crop age is counted from planting day:
        Planting day = 0
        Next day = 1
    """

    initial = int(crop["len_ini_d"])
    development = int(crop["len_dev_d"])
    mid = int(crop["len_mid_d"])
    late = int(crop["len_late_d"])

    duration = initial + development + mid + late

    if crop_age_days < 0:
        raise ValueError("Crop age cannot be negative.")

    if crop_age_days >= duration:
        raise ValueError("Crop lifecycle has completed.")

    if crop_age_days < initial:
        stage = "initial"

        stage_day = crop_age_days + 1

        stage_duration = initial

    elif crop_age_days < initial + development:
        stage = "development"

        stage_day = crop_age_days - initial + 1

        stage_duration = development

    elif crop_age_days < initial + development + mid:
        stage = "mid"

        stage_day = (
            crop_age_days - initial - development + 1
        )

        stage_duration = mid

    else:
        stage = "late"

        stage_day = (
            crop_age_days
            - initial
            - development
            - mid
            + 1
        )

        stage_duration = late

    return {
        "growth_stage": stage,
        "stage_day": stage_day,
        "stage_duration_days": stage_duration,
        "crop_age_days": crop_age_days,
        "crop_duration_days": duration
    }


def calculate_root_depth(
    crop,
    crop_age_days,
    initial_root_depth_m=0.10
):
    """
    Estimate daily crop root depth.

    Assumptions:
        - CSV root_depth_m represents maximum root depth.
        - Initial root depth defaults to 0.10 m.
        - Root depth increases linearly until the
          end of the development stage.
        - Root depth remains at maximum afterwards.

    This is a provisional model, not a measured
    crop-specific root growth curve.
    """

    maximum_root_depth = float(
        crop["root_depth_m"]
    )

    initial = int(crop["len_ini_d"])
    development = int(crop["len_dev_d"])

    if maximum_root_depth <= 0:
        raise ValueError("Maximum root depth must be positive.")

    if initial_root_depth_m <= 0:
        raise ValueError("Initial root depth must be positive.")

    if initial_root_depth_m > maximum_root_depth:
        raise ValueError(
            "Initial root depth cannot exceed maximum root depth."
        )

    if crop_age_days < 0:
        raise ValueError("Crop age cannot be negative.")

    growth_period = initial + development

    progress = min(
        crop_age_days / growth_period,
        1.0
    )

    root_depth = (
        initial_root_depth_m
        + (
            maximum_root_depth
            - initial_root_depth_m
        ) * progress
    )

    return root_depth


def get_crop_growth_state(
    crop,
    planting_date,
    observation_date=None,
    initial_root_depth_m=0.10
):
    """
    Calculate current crop growth information.

    Inputs:
        crop: Crop reference row.
        planting_date: Crop planting date.
        observation_date: Date of observation.
        initial_root_depth_m: Assumed initial root depth.

    Returns:
        Crop age, growth stage and estimated root depth.
    """

    planting = parse_date(planting_date)

    if observation_date is None:
        observation = date.today()
    else:
        observation = parse_date(observation_date)

    if observation < planting:
        raise ValueError(
            "Observation date cannot precede planting date."
        )

    crop_age = (observation - planting).days

    stage_info = calculate_growth_stage(
        crop,
        crop_age
    )

    root_depth = calculate_root_depth(
        crop,
        crop_age,
        initial_root_depth_m
    )

    return {
        "planting_date": planting.isoformat(),
        "observation_date": observation.isoformat(),
        **stage_info,
        "root_depth_m": round(root_depth, 4),
        "root_depth_cm": round(root_depth * 100, 2)
    }


def generate_growth_schedule(
    crop,
    planting_date,
    initial_root_depth_m=0.10
):
    """
    Generate a daily crop growth schedule
    for the entire crop lifecycle.
    """

    planting = parse_date(planting_date)

    duration = get_crop_duration(crop)

    schedule = []

    for day in range(duration):

        observation = planting + timedelta(days=day)

        state = get_crop_growth_state(
            crop=crop,
            planting_date=planting,
            observation_date=observation,
            initial_root_depth_m=initial_root_depth_m
        )

        schedule.append(state)

    return schedule
