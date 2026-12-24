"""
core/fatigue.py — Fatigue calculation logic.
"""

def calculate_fatigue(
    sleep_hours: float,
    heart_rate: float,
    training_load: float,
    stress_level: float = 5.0,
    hydration_level: float = 2.0,
    daily_steps: int = 8000,
    resting_heart_rate: int = 70
) -> float:
    """
    Calculate fatigue score based on multiple physiological factors.

    Args:
        sleep_hours: Hours of sleep (0-12)
        heart_rate: Average heart rate during activity (bpm)
        training_load: Training intensity/load factor (0-10)
        stress_level: Self-reported stress (1-10)
        hydration_level: Liters of water consumed (0-5)
        daily_steps: Daily step count
        resting_heart_rate: Resting heart rate (bpm)

    Returns:
        Fatigue score (0-14)
    """
    # Base fatigue from sleep and HR
    sleep_factor = max(0, (8 - sleep_hours) * 0.8)  # Less sleep = more fatigue
    hr_factor = max(0, (heart_rate - 120) * 0.05)   # Higher HR = more fatigue

    # Training and recovery factors
    training_factor = training_load * 0.7
    stress_factor = (stress_level - 5) * 0.3  # Stress above 5 increases fatigue

    # Hydration and activity factors
    hydration_factor = max(0, (3 - hydration_level) * 0.5)  # Dehydration increases fatigue
    steps_factor = min(2, max(0, (daily_steps - 10000) * 0.0001))  # Very high steps add fatigue

    # Resting HR factor (elevated RHR indicates poor recovery)
    rhr_factor = max(0, (resting_heart_rate - 60) * 0.1)

    # Combine factors
    fatigue_score = (
        sleep_factor +
        hr_factor +
        training_factor +
        stress_factor +
        hydration_factor +
        steps_factor +
        rhr_factor
    )

    # Clamp to 0-14 range
    return max(0, min(14, fatigue_score))