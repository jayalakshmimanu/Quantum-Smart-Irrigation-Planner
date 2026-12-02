
from pathlib import Path
import pandas as pd


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


def load_crop_parameters():
    """Load and validate crop reference data."""

    path = DATA_DIR / "crop_reference.csv"
    df = pd.read_csv(path)

    required = [
        "crop",
        "kc_ini",
        "kc_mid",
        "kc_end",
        "len_ini_d",
        "len_dev_d",
        "len_mid_d",
        "len_late_d",
        "root_depth_m",
        "depletion_p",
    ]

    missing = set(required) - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing crop columns: {sorted(missing)}"
        )

    if df["crop"].duplicated().any():
        raise ValueError("Duplicate crop names found.")

    numeric = required[1:]

    if df[numeric].isna().any().any():
        raise ValueError("Missing crop parameter values.")

    if (df[numeric] < 0).any().any():
        raise ValueError("Negative crop parameters found.")

    if (df["root_depth_m"] <= 0).any():
        raise ValueError("Root depth must be positive.")

    if not df["depletion_p"].between(0, 1).all():
        raise ValueError("Depletion factor must be between 0 and 1.")

    duration_columns = [
        "len_ini_d",
        "len_dev_d",
        "len_mid_d",
        "len_late_d",
    ]

    if (df[duration_columns] <= 0).any().any():
        raise ValueError("Crop stage durations must be positive.")

    return df


def load_soil_parameters():
    """Load and validate soil hydraulic properties."""

    path = DATA_DIR / "soil_reference.csv"
    df = pd.read_csv(path)

    required = [
        "soil_type",
        "field_capacity_vol",
        "wilting_point_vol",
        "available_water_mm_per_m",
    ]

    missing = set(required) - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing soil columns: {sorted(missing)}"
        )

    if df["soil_type"].duplicated().any():
        raise ValueError("Duplicate soil types found.")

    if df[required].isna().any().any():
        raise ValueError("Missing soil parameter values.")

    if not (
        df["field_capacity_vol"] >
        df["wilting_point_vol"]
    ).all():
        raise ValueError(
            "Field capacity must exceed wilting point."
        )

    if (df["available_water_mm_per_m"] <= 0).any():
        raise ValueError("Available water must be positive.")

    return df


def load_irrigation_efficiency():
    """Load irrigation application efficiencies."""

    path = DATA_DIR / "efficiency_reference.csv"
    df = pd.read_csv(path)

    required = [
        "irrigation_method",
        "application_efficiency",
    ]

    if not set(required).issubset(df.columns):
        raise ValueError("Invalid efficiency reference columns.")

    if df["irrigation_method"].duplicated().any():
        raise ValueError("Duplicate irrigation methods found.")

    efficiency = df["application_efficiency"]

    if not efficiency.between(0, 1, inclusive="right").all():
        raise ValueError("Invalid irrigation efficiency.")

    if (efficiency == 0).any():
        raise ValueError("Efficiency cannot be zero.")

    return df


def get_crop(crop_name):
    df = load_crop_parameters()

    result = df[
        df["crop"].str.casefold() == crop_name.casefold()
    ]

    if result.empty:
        raise ValueError(f"Crop not found: {crop_name}")

    return result.iloc[0]


def get_soil(soil_name):
    df = load_soil_parameters()

    result = df[
        df["soil_type"].str.casefold() == soil_name.casefold()
    ]

    if result.empty:
        raise ValueError(f"Soil type not found: {soil_name}")

    return result.iloc[0]


def get_efficiency(method):
    df = load_irrigation_efficiency()

    result = df[
        df["irrigation_method"].str.casefold()
        == method.casefold()
    ]

    if result.empty:
        raise ValueError(
            f"Irrigation method not found: {method}"
        )

    return float(result.iloc[0]["application_efficiency"])
