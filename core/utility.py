"""
core/utility.py — Utility-based decision functions.
"""

def calculate_readiness_score(
    sleep_hours: float,
    fatigue_level: float,
    heart_rate: float,
    stress_level: float,
    hydration_level: float,
) -> dict:
    """
    Calculate how ready an athlete is to train (0-100).

    Returns dict with score, label, and components.
    """
    # Weights for multi-attribute utility
    WEIGHTS = {
        "sleep": 0.25,
        "fatigue": 0.25,
        "heart_rate": 0.20,
        "stress": 0.15,
        "hydration": 0.15,
    }

    def _normalize(value, min_val, max_val):
        if max_val == min_val:
            return 0.0
        normalized = (value - min_val) / (max_val - min_val)
        return max(0.0, min(1.0, normalized))

    # Normalize each factor
    sleep_norm = _normalize(sleep_hours, 0, 12)
    fatigue_norm = 1 - _normalize(fatigue_level, 0, 14)  # Inverse
    hr_norm = 1 - _normalize(heart_rate, 40, 200)       # Inverse
    stress_norm = 1 - _normalize(stress_level, 1, 10)    # Inverse
    hydration_norm = _normalize(hydration_level, 0, 5)

    # Weighted sum
    weighted = {
        "sleep": sleep_norm * WEIGHTS["sleep"],
        "fatigue": fatigue_norm * WEIGHTS["fatigue"],
        "heart_rate": hr_norm * WEIGHTS["heart_rate"],
        "stress": stress_norm * WEIGHTS["stress"],
        "hydration": hydration_norm * WEIGHTS["hydration"],
    }

    score = round(sum(weighted.values()) * 100, 1)

    # Label mapping
    if score >= 75:
        label = "Excellent — ready for high-intensity training"
    elif score >= 55:
        label = "Good — moderate training recommended"
    elif score >= 35:
        label = "Fair — light training or active recovery"
    else:
        label = "Low — rest and recovery recommended"

    components = {
        "sleep": {"normalized": round(sleep_norm, 3), "contribution": round(weighted["sleep"] * 100, 1)},
        "fatigue": {"normalized": round(fatigue_norm, 3), "contribution": round(weighted["fatigue"] * 100, 1)},
        "heart_rate": {"normalized": round(hr_norm, 3), "contribution": round(weighted["heart_rate"] * 100, 1)},
        "stress": {"normalized": round(stress_norm, 3), "contribution": round(weighted["stress"] * 100, 1)},
        "hydration": {"normalized": round(hydration_norm, 3), "contribution": round(weighted["hydration"] * 100, 1)},
    }

    return {"score": score, "label": label, "components": components}


def calculate_expected_utility(readiness_score: float, injury_risk: float) -> dict:
    """
    Calculate Expected Utility: EU = (1 - risk) * benefit - risk * cost

    Returns dict with expected_utility_value, recommended_intensity, explanation, components.
    """
    benefit = readiness_score
    cost = 100.0  # Fixed injury cost

    p_safe = 1.0 - injury_risk
    eu = (p_safe * benefit) - (injury_risk * cost)
    expected_utility = round(eu, 1)

    # Map to intensity
    if expected_utility >= 50:
        recommended_intensity = "High"
    elif expected_utility >= 20:
        recommended_intensity = "Moderate"
    else:
        recommended_intensity = "Recovery"

    # Explanation
    if expected_utility > 50:
        explanation = f"High expected utility ({expected_utility}) supports intense training with low risk."
    elif expected_utility > 0:
        explanation = f"Positive expected utility ({expected_utility}) allows moderate training."
    else:
        explanation = f"Negative expected utility ({expected_utility}) requires recovery to avoid injury."

    components = {
        "benefit": round(benefit, 1),
        "cost": round(cost, 1),
        "p_safe": round(p_safe, 3),
        "p_injury": round(injury_risk, 3),
        "positive_term": round(p_safe * benefit, 1),
        "negative_term": round(injury_risk * cost, 1)
    }

    return {
        "expected_utility_value": expected_utility,
        "recommended_intensity": recommended_intensity,
        "explanation": explanation,
        "components": components
    }