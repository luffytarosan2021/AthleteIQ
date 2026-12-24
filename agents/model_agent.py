"""
agents/model_agent.py — Trend-based agent that analyzes fatigue history and incorporates expected utility.
"""

class ModelAgent:
    """Trend-based agent that analyzes fatigue history with expected utility considerations."""

    def analyze_trend(self, fatigue_history: list, expected_utility: float = None) -> str:
        """
        Analyze fatigue trend over last 3 days, considering expected utility.

        Args:
            fatigue_history: List of fatigue scores (last 3 days)
            expected_utility: Current expected utility value (optional)

        Returns:
            Trend string: "Increasing Fatigue", "Recovering", "Stable", "Fluctuating", "High Risk Increasing"
        """
        if len(fatigue_history) < 3:
            return "Insufficient Data"

        recent = fatigue_history[-3:]

        # Calculate trend direction
        if recent[-1] > recent[-2] > recent[-3]:
            trend = "Increasing Fatigue"
        elif recent[-1] < recent[-2] < recent[-3]:
            trend = "Recovering"
        elif all(abs(recent[i] - recent[i-1]) < 1.5 for i in range(1, len(recent))):
            trend = "Stable"
        else:
            trend = "Fluctuating"

        # Incorporate expected utility if available
        if expected_utility is not None:
            if expected_utility < 0 and trend == "Increasing Fatigue":
                trend = "High Risk Increasing"
            elif expected_utility < 20 and trend == "Increasing Fatigue":
                trend = "Concerning Increasing"

        return trend

    def predict_next_fatigue(self, fatigue_history: list) -> float:
        """
        Simple linear prediction of next day's fatigue based on trend.

        Args:
            fatigue_history: List of recent fatigue scores

        Returns:
            Predicted fatigue score for next day
        """
        if len(fatigue_history) < 2:
            return fatigue_history[-1] if fatigue_history else 7.0

        # Simple linear trend
        recent = fatigue_history[-3:] if len(fatigue_history) >= 3 else fatigue_history
        slope = (recent[-1] - recent[0]) / len(recent)
        prediction = recent[-1] + slope

        # Clamp to reasonable range
        return max(0, min(14, prediction))

    def assess_trend_risk(self, trend: str, current_fatigue: float) -> dict:
        """
        Assess the risk level of the current trend.

        Args:
            trend: Trend string from analyze_trend
            current_fatigue: Current fatigue score

        Returns:
            Dict with risk assessment
        """
        risk_levels = {
            "High Risk Increasing": {"level": "Critical", "factor": 1.5},
            "Concerning Increasing": {"level": "High", "factor": 1.2},
            "Increasing Fatigue": {"level": "Moderate", "factor": 1.0},
            "Recovering": {"level": "Low", "factor": 0.7},
            "Stable": {"level": "Low", "factor": 0.8},
            "Fluctuating": {"level": "Moderate", "factor": 1.0},
            "Insufficient Data": {"level": "Unknown", "factor": 1.0}
        }

        base_risk = risk_levels.get(trend, {"level": "Moderate", "factor": 1.0})

        # Adjust based on current fatigue level
        fatigue_factor = min(2.0, current_fatigue / 7.0)  # Max 2x risk at fatigue 14

        return {
            "level": base_risk["level"],
            "factor": base_risk["factor"] * fatigue_factor,
            "description": f"{trend} with fatigue {current_fatigue:.1f}"
        }