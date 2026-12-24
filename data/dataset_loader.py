"""
data/dataset_loader.py — Dataset loading and athlete data extraction.
"""

import pandas as pd
import random
from core.fatigue import calculate_fatigue

def load_dataset(csv_path: str) -> pd.DataFrame:
    """
    Load the health fitness dataset.

    Args:
        csv_path: Path to the CSV file

    Returns:
        Pandas DataFrame with the dataset
    """
    try:
        df = pd.read_csv(csv_path)
        return df
    except FileNotFoundError:
        print(f"Dataset file not found: {csv_path}")
        return pd.DataFrame()
    except Exception as e:
        print(f"Error loading dataset: {e}")
        return pd.DataFrame()

def get_athlete_from_row(row: pd.Series) -> dict:
    """
    Extract athlete data from a dataset row.

    Args:
        row: Pandas Series representing a dataset row

    Returns:
        Dict with athlete metrics
    """
    athlete = {
        "id": f"A{random.randint(1000, 9999)}",  # Generate random ID
        "name": f"Athlete_{random.randint(1, 1000)}",
        "sport": str(row.get("activity_type", "Running")),
        "metrics": {
            "sleep_hours": float(row.get("hours_sleep", 7.0)),
            "heart_rate": float(row.get("avg_heart_rate", 100.0)),
            "resting_heart_rate": int(row.get("resting_heart_rate", 70)),
            "stress_level": float(row.get("stress_level", 5.0)),
            "hydration_level": float(row.get("hydration_level", 2.0)),
            "daily_steps": int(row.get("daily_steps", 8000)),
            "training_intensity": str(row.get("intensity", "Medium")),
        }
    }

    # Calculate training load from intensity
    intensity_map = {"Low": 3, "Medium": 6, "High": 9}
    athlete["training_load"] = intensity_map.get(athlete["metrics"]["training_intensity"], 6)

    # Calculate current fatigue
    athlete["fatigue"] = calculate_fatigue(
        sleep_hours=athlete["metrics"]["sleep_hours"],
        heart_rate=athlete["metrics"]["heart_rate"],
        training_load=athlete["training_load"],
        stress_level=athlete["metrics"]["stress_level"],
        hydration_level=athlete["metrics"]["hydration_level"],
        daily_steps=athlete["metrics"]["daily_steps"],
        resting_heart_rate=athlete["metrics"]["resting_heart_rate"]
    )

    return athlete

def sample_athletes(df: pd.DataFrame, n: int = 5, sport_filter: str = None) -> list:
    """
    Sample n athletes from the dataset.

    Args:
        df: Dataset DataFrame
        n: Number of athletes to sample
        sport_filter: Optional sport to filter by

    Returns:
        List of athlete dictionaries
    """
    if df.empty:
        return []

    # Filter by sport if specified
    if sport_filter:
        filtered_df = df[df["activity_type"] == sport_filter]
        if len(filtered_df) == 0:
            filtered_df = df  # Fallback to all sports
    else:
        filtered_df = df

    # Sample athletes
    indices = random.sample(range(len(filtered_df)), min(n, len(filtered_df)))
    athletes = []

    for idx in indices:
        row = filtered_df.iloc[idx]
        athlete = get_athlete_from_row(row)
        athletes.append(athlete)

    return athletes

def simulate_daily_variation(base_metrics: dict, day: int) -> dict:
    """
    Add daily variation to athlete metrics.

    Args:
        base_metrics: Base metrics dict
        day: Day number for variation seed

    Returns:
        Dict with varied metrics
    """
    random.seed(day)  # Deterministic variation per day

    varied = base_metrics.copy()

    # Add small random variations
    varied["sleep_hours"] = max(0.1, base_metrics["sleep_hours"] + random.uniform(-1.5, 1.5))
    varied["heart_rate"] = max(40, base_metrics["heart_rate"] + random.uniform(-5, 5))
    varied["stress_level"] = max(1, min(10, base_metrics["stress_level"] + random.uniform(-1, 1)))
    varied["hydration_level"] = max(0.5, min(4.0, base_metrics["hydration_level"] + random.uniform(-0.3, 0.3)))
    varied["daily_steps"] = max(1000, base_metrics["daily_steps"] + random.randint(-1000, 1000))
    varied["resting_heart_rate"] = max(50, base_metrics["resting_heart_rate"] + random.randint(-3, 3))

    return varied