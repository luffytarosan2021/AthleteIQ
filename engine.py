def final_decision(reflex_decision, trend, goal_adjusted):
    """
    Combines reflex agent output, trend analysis, and goal-adjusted recommendation
    into a final training recommendation.
    """
    # Recovery always takes priority
    if reflex_decision in ["Full Recovery", "Recovery"]:
        return reflex_decision

    # If fatigue is increasing despite moderate load, downgrade intensity
    if trend == "Increasing Fatigue" and reflex_decision == "High Intensity Training":
        return "Moderate Training"

    # Use goal-adjusted recommendation when athlete is in good shape
    return goal_adjusted


def generate_explanation(fatigue_score, decision, trend, breakdown):
    """Generates a natural language explanation of the recommendation."""
    lines = []

    if fatigue_score > 9:
        lines.append("Your body is showing signs of serious fatigue.")
    elif fatigue_score > 7:
        lines.append("Your fatigue levels are elevated.")
    elif fatigue_score >= 4:
        lines.append("You're showing moderate fatigue.")
    else:
        lines.append("You're in great shape today!")

    # Add trend context
    if trend == "Increasing Fatigue":
        lines.append("Your fatigue has been building over recent sessions — be cautious.")
    elif trend == "Recovering":
        lines.append("You're trending in the right direction — recovery is working.")
    elif trend == "Stable":
        lines.append("Your fatigue levels have been consistent.")

    # Add decision reasoning
    if decision in ["Full Recovery", "Recovery"]:
        lines.append("Rest is your best performance tool right now.")
    elif decision == "Moderate Training":
        lines.append("A controlled, moderate session will keep you progressing without overloading.")
    else:
        lines.append("All systems go — push yourself today.")

    # Key factor
    worst = max(breakdown.items(), key=lambda x: x[1]["score"])
    if worst[1]["score"] > 0:
        lines.append(f"Watch your {worst[0].lower()}: {worst[1]['note']}.")

    return " ".join(lines)
