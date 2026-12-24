import pandas as pd
from typing import Dict, Optional

def load_dataset(filepath: str) -> pd.DataFrame:
    """Load the health/fitness dataset from CSV."""
    try:
        df = pd.read_csv(filepath)
        return df
    except Exception as e:
        raise Exception(f"Error loading dataset: {str(e)}")

def get_athlete_from_csv(row: pd.Series) -> Dict:
    """Extract athlete profile information from a CSV row."""
    return {
        "participant_id": int(row.get("participant_id", 0)),
        "date": str(row.get("date", "Unknown")),
        "age": int(row.get("age", 25)),
        "gender": str(row.get("gender", "Unknown")),
        "height_cm": float(row.get("height_cm", 170)),
        "weight_kg": float(row.get("weight_kg", 70)),
        "activity_type": str(row.get("activity_type", "Running")),
        "bmi": float(row.get("bmi", 24.0)),
        "fitness_level": float(row.get("fitness_level", 0.5)),
        "health_condition": str(row.get("health_condition", "None")),
        "smoking_status": str(row.get("smoking_status", "Never")),
    }

def calculate_fatigue(sleep_hours, heart_rate, training_load, stress_level=5, hydration_level=2.0, daily_steps=8000, resting_heart_rate=70):
    """
    Enhanced fatigue calculation using all available dataset features.
    Returns a score from 0-14 (low to high fatigue).
    """
    fatigue = 0

    # Sleep factor (0-3 pts)
    if sleep_hours < 6:
        fatigue += 3
    elif sleep_hours < 7:
        fatigue += 2
    elif sleep_hours < 8:
        fatigue += 1

    # Heart rate factor (0-3 pts)
    if heart_rate > 160:
        fatigue += 3
    elif heart_rate > 130:
        fatigue += 2
    else:
        fatigue += 1

    # Training load factor (0-4 pts)
    if training_load > 7:
        fatigue += 4
    elif training_load > 4:
        fatigue += 2
    else:
        fatigue += 1

    # Stress level factor (0-2 pts)
    if stress_level >= 8:
        fatigue += 2
    elif stress_level >= 5:
        fatigue += 1

    # Hydration factor (0-2 pts)
    if hydration_level < 1.5:
        fatigue += 2
    elif hydration_level < 2.5:
        fatigue += 1

    # Daily steps (activity/recovery indicator) (0-1 pt)
    if daily_steps < 5000:
        fatigue += 1

    # Resting heart rate (0-1 pt)
    if resting_heart_rate > 80:
        fatigue += 1

    return round(fatigue, 1)

def get_fatigue_breakdown(sleep_hours, heart_rate, training_load, stress_level=5, hydration_level=2.0, daily_steps=8000, resting_heart_rate=70):
    """Returns a dict showing each factor's contribution."""
    breakdown = {}

    if sleep_hours < 6:
        breakdown["Sleep"] = {"score": 3, "status": "Critical", "note": f"{sleep_hours}h is far below optimal"}
    elif sleep_hours < 7:
        breakdown["Sleep"] = {"score": 2, "status": "Poor", "note": f"{sleep_hours}h sleep is below recommended"}
    elif sleep_hours < 8:
        breakdown["Sleep"] = {"score": 1, "status": "Fair", "note": f"{sleep_hours}h sleep is slightly low"}
    else:
        breakdown["Sleep"] = {"score": 0, "status": "Good", "note": f"{sleep_hours}h sleep is optimal"}

    if heart_rate > 90:
        breakdown["Heart Rate"] = {"score": 3, "status": "Critical", "note": f"HR {heart_rate} bpm is elevated"}
    elif heart_rate > 75:
        breakdown["Heart Rate"] = {"score": 2, "status": "Moderate", "note": f"HR {heart_rate} bpm is slightly high"}
    else:
        breakdown["Heart Rate"] = {"score": 1, "status": "Good", "note": f"HR {heart_rate} bpm is normal"}

    if training_load > 7:
        breakdown["Training Load"] = {"score": 4, "status": "Heavy", "note": "Very high training intensity"}
    elif training_load > 4:
        breakdown["Training Load"] = {"score": 2, "status": "Moderate", "note": "Moderate training load"}
    else:
        breakdown["Training Load"] = {"score": 1, "status": "Light", "note": "Low training load"}

    if stress_level >= 8:
        breakdown["Stress"] = {"score": 2, "status": "High", "note": f"Stress level {stress_level}/10 is elevated"}
    elif stress_level >= 5:
        breakdown["Stress"] = {"score": 1, "status": "Moderate", "note": f"Stress level {stress_level}/10"}
    else:
        breakdown["Stress"] = {"score": 0, "status": "Low", "note": f"Stress level {stress_level}/10 is well managed"}

    if hydration_level < 1.5:
        breakdown["Hydration"] = {"score": 2, "status": "Dehydrated", "note": f"{hydration_level}L is critically low"}
    elif hydration_level < 2.5:
        breakdown["Hydration"] = {"score": 1, "status": "Low", "note": f"{hydration_level}L is below recommended"}
    else:
        breakdown["Hydration"] = {"score": 0, "status": "Good", "note": f"{hydration_level}L is adequate"}

    return breakdown
