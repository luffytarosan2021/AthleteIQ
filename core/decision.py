"""
core/decision.py — Final decision integration with expected utility.
"""

from core.utility import calculate_expected_utility

def final_decision(
    reflex_decision: str,
    trend: str,
    goal_adjusted: str,
    expected_utility: float = None,
    injury_risk: float = None
) -> str:
    """
    Combine all agent inputs with expected utility for final decision.

    Args:
        reflex_decision: Decision from ReflexAgent
        trend: Trend from ModelAgent
        goal_adjusted: Decision from GoalAgent
        expected_utility: Expected utility value
        injury_risk: Injury risk probability

    Returns:
        Final decision string
    """
    # Priority hierarchy: Safety > Expected Utility > Goal > Trend > Reflex

    # Safety override: if expected utility is very negative, force recovery
    if expected_utility is not None and expected_utility < -20:
        return "Full Recovery"

    # High injury risk override
    if injury_risk is not None and injury_risk > 0.7:
        return "Full Recovery"

    # Expected utility guidance
    if expected_utility is not None:
        if expected_utility < 0:
            eu_intensity = "Recovery"
        elif expected_utility < 20:
            eu_intensity = "Moderate Training" if reflex_decision not in ["Full Recovery", "Recovery"] else reflex_decision
        else:
            eu_intensity = "High Intensity Training"

        decision_hierarchy = ["Full Recovery", "Recovery", "Moderate Training", "High Intensity Training"]
        goal_idx = decision_hierarchy.index(goal_adjusted) if goal_adjusted in decision_hierarchy else decision_hierarchy.index(reflex_decision)
        eu_idx = decision_hierarchy.index(eu_intensity) if eu_intensity in decision_hierarchy else decision_hierarchy.index(reflex_decision)

        # Take the more conservative of goal-adjusted and EU-based decision
        final_idx = min(goal_idx, eu_idx)
        return decision_hierarchy[final_idx]

    # Fallback to goal-adjusted decision
    return goal_adjusted


def generate_explanation(
    reflex_decision: str,
    trend: str,
    goal_result: dict,
    expected_utility: float,
    injury_risk: float,
    fatigue_score: float
) -> str:
    """
    Generate comprehensive explanation including fatigue, risk, and utility reasoning.

    Returns:
        Detailed explanation string
    """
    explanation_parts = []

    # Fatigue reasoning
    if fatigue_score > 11:
        explanation_parts.append(f"Severe fatigue ({fatigue_score:.1f}/14) detected")
    elif fatigue_score > 8.5:
        explanation_parts.append(f"High fatigue ({fatigue_score:.1f}/14) requires recovery")
    elif fatigue_score > 5:
        explanation_parts.append(f"Moderate fatigue ({fatigue_score:.1f}/14) suggests controlled training")
    else:
        explanation_parts.append(f"Low fatigue ({fatigue_score:.1f}/14) allows high intensity")

    # Risk reasoning
    risk_pct = injury_risk * 100 if injury_risk else 0
    if risk_pct > 50:
        explanation_parts.append(f"High injury risk ({risk_pct:.1f}%) makes expected utility negative")
    elif risk_pct > 30:
        explanation_parts.append(f"Moderate injury risk ({risk_pct:.1f}%) requires caution")

    # Utility reasoning
    if expected_utility < 0:
        explanation_parts.append(f"Expected utility ({expected_utility:.1f}) is negative - recovery prioritized")
    elif expected_utility < 20:
        explanation_parts.append(f"Expected utility ({expected_utility:.1f}) is low - conservative approach")
    else:
        explanation_parts.append(f"Expected utility ({expected_utility:.1f}) supports training intensity")

    # Goal consideration
    if goal_result:
        explanation_parts.append(f"Goal '{goal_result.get('goal', 'general')}' factored into decision")

    # Trend consideration
    if trend and trend != "Stable":
        explanation_parts.append(f"Trend: {trend}")

    return ". ".join(explanation_parts)