"""
core/risk.py — Injury risk estimation for decision theory.
"""

def calculate_injury_risk(fatigue_level: float, heart_rate: float, sleep_hours: float) -> dict:
    """
    Estimate injury risk probability (0-1).

    Returns dict with probability, percentage, level, factors, explanation.
    """
    RISK_WEIGHTS = {"fatigue": 0.50, "heart_rate": 0.30, "sleep": 0.20}

    def _normalize(value, min_val, max_val):
        if max_val == min_val:
            return 0.0
        normalized = (value - min_val) / (max_val - min_val)
        return max(0.0, min(1.0, normalized))

    fatigue_risk = _normalize(fatigue_level, 1, 10)
    hr_risk = _normalize(heart_rate, 40, 200)
    sleep_risk = 1 - _normalize(sleep_hours, 0, 12)

    raw_risk = (
        RISK_WEIGHTS["fatigue"] * fatigue_risk +
        RISK_WEIGHTS["heart_rate"] * hr_risk +
        RISK_WEIGHTS["sleep"] * sleep_risk
    )

    probability = round(max(0.02, min(0.95, raw_risk)), 3)
    percentage = round(probability * 100, 1)

    if probability >= 0.75:
        level = "Critical"
    elif probability >= 0.50:
        level = "High"
    elif probability >= 0.30:
        level = "Moderate"
    else:
        level = "Low"

    factors = {
        "fatigue": {"contribution": round(RISK_WEIGHTS["fatigue"] * fatigue_risk, 3)},
        "heart_rate": {"contribution": round(RISK_WEIGHTS["heart_rate"] * hr_risk, 3)},
        "sleep": {"contribution": round(RISK_WEIGHTS["sleep"] * sleep_risk, 3)},
    }

    explanation = []
    if fatigue_risk > 0.7:
        explanation.append(f"High fatigue ({fatigue_level:.1f}) contributes significantly to injury risk")
    if hr_risk > 0.6:
        explanation.append(f"Elevated heart rate ({heart_rate} bpm) increases cardiovascular strain")
    if sleep_risk > 0.6:
        explanation.append(f"Low sleep ({sleep_hours}h) impairs recovery and control")

    return {
        "probability": probability,
        "percentage": percentage,
        "level": level,
        "factors": factors,
        "explanation": explanation
    }
