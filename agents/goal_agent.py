"""
agents/goal_agent.py — Adjusts recommendations based on athlete's fitness goal and expected utility.
"""

class GoalAgent:
    """Adjusts recommendations based on athlete's fitness goal with expected utility optimization."""

    GOAL_MODIFIERS = {
        "lose_weight": {
            "High Intensity Training": {"intensity": "High Intensity Training", "eu_threshold": 40, "risk_tolerance": 0.3},
            "Moderate Training": {"intensity": "Moderate Training + Cardio", "eu_threshold": 20, "risk_tolerance": 0.4},
            "Recovery": {"intensity": "Active Recovery", "eu_threshold": 0, "risk_tolerance": 0.6},
            "Full Recovery": {"intensity": "Rest Day", "eu_threshold": -10, "risk_tolerance": 0.8},
        },
        "build_endurance": {
            "High Intensity Training": {"intensity": "Long Steady Run", "eu_threshold": 50, "risk_tolerance": 0.2},
            "Moderate Training": {"intensity": "Zone 2 Cardio", "eu_threshold": 25, "risk_tolerance": 0.3},
            "Recovery": {"intensity": "Light Jog + Stretch", "eu_threshold": 10, "risk_tolerance": 0.5},
            "Full Recovery": {"intensity": "Full Rest", "eu_threshold": 0, "risk_tolerance": 0.7},
        },
        "build_strength": {
            "High Intensity Training": {"intensity": "Heavy Strength Session", "eu_threshold": 45, "risk_tolerance": 0.25},
            "Moderate Training": {"intensity": "Moderate Lifting", "eu_threshold": 20, "risk_tolerance": 0.35},
            "Recovery": {"intensity": "Mobility + Light Weights", "eu_threshold": 5, "risk_tolerance": 0.5},
            "Full Recovery": {"intensity": "Full Rest", "eu_threshold": -5, "risk_tolerance": 0.7},
        },
        "general_fitness": {
            "High Intensity Training": {"intensity": "High Intensity Training", "eu_threshold": 40, "risk_tolerance": 0.3},
            "Moderate Training": {"intensity": "Moderate Training", "eu_threshold": 15, "risk_tolerance": 0.4},
            "Recovery": {"intensity": "Recovery", "eu_threshold": 0, "risk_tolerance": 0.6},
            "Full Recovery": {"intensity": "Full Recovery", "eu_threshold": -10, "risk_tolerance": 0.8},
        },
        "competition_prep": {
            "High Intensity Training": {"intensity": "Competition Intensity", "eu_threshold": 60, "risk_tolerance": 0.1},
            "Moderate Training": {"intensity": "Taper Training", "eu_threshold": 30, "risk_tolerance": 0.2},
            "Recovery": {"intensity": "Active Recovery", "eu_threshold": 15, "risk_tolerance": 0.4},
            "Full Recovery": {"intensity": "Full Rest", "eu_threshold": 5, "risk_tolerance": 0.6},
        }
    }

    def adjust(self, base_decision: str, goal: str, expected_utility: float = None, injury_risk: float = None) -> dict:
        """
        Adjust base decision based on athlete goal and expected utility.

        Args:
            base_decision: Base decision from reflex agent
            goal: Athlete's fitness goal
            expected_utility: Current expected utility value
            injury_risk: Current injury risk probability

        Returns:
            Dict with adjusted decision and reasoning
        """
        goal_key = goal.lower().replace(" ", "_")
        modifiers = self.GOAL_MODIFIERS.get(goal_key, self.GOAL_MODIFIERS["general_fitness"])

        base_modifier = modifiers.get(base_decision, modifiers["Moderate Training"])

        # Apply expected utility optimization
        if expected_utility is not None:
            # If EU is too low for the goal's threshold, downgrade intensity
            if expected_utility < base_modifier["eu_threshold"]:
                # Find a safer alternative
                safer_options = []
                for decision, mod in modifiers.items():
                    if mod["eu_threshold"] <= expected_utility:
                        safer_options.append((decision, mod))

                if safer_options:
                    # Choose the most intense safe option
                    safer_options.sort(key=lambda x: ["Full Recovery", "Recovery", "Moderate Training", "High Intensity Training"].index(x[0]))
                    base_decision, base_modifier = safer_options[-1]

        # Apply risk tolerance check
        if injury_risk is not None and injury_risk > base_modifier["risk_tolerance"]:
            # Risk too high for this goal's tolerance - downgrade
            decision_hierarchy = ["Full Recovery", "Recovery", "Moderate Training", "High Intensity Training"]
            current_idx = decision_hierarchy.index(base_decision)

            # Find safer option within risk tolerance
            for i in range(current_idx - 1, -1, -1):
                safer_decision = decision_hierarchy[i]
                safer_mod = modifiers.get(safer_decision, base_modifier)
                if injury_risk <= safer_mod["risk_tolerance"]:
                    base_decision = safer_decision
                    base_modifier = safer_mod
                    break

        return {
            "decision": base_modifier["intensity"],
            "base_decision": base_decision,
            "goal": goal,
            "eu_threshold": base_modifier["eu_threshold"],
            "risk_tolerance": base_modifier["risk_tolerance"],
            "reasoning": self._generate_reasoning(base_decision, goal, expected_utility, injury_risk)
        }

    def _generate_reasoning(self, decision: str, goal: str, expected_utility: float = None, injury_risk: float = None) -> str:
        """Generate explanation for the goal-based adjustment."""
        reasoning_parts = [f"For {goal} goal: {decision}"]

        if expected_utility is not None:
            if expected_utility < 0:
                reasoning_parts.append(f"Expected utility ({expected_utility:.1f}) is negative - prioritizing safety")
            elif expected_utility < 20:
                reasoning_parts.append(f"Expected utility ({expected_utility:.1f}) is low - conservative approach")
            else:
                reasoning_parts.append(f"Expected utility ({expected_utility:.1f}) supports this intensity")

        if injury_risk is not None:
            risk_pct = injury_risk * 100
            if risk_pct > 50:
                reasoning_parts.append(f"High injury risk ({risk_pct:.1f}%) - intensity reduced")
            elif risk_pct > 30:
                reasoning_parts.append(f"Moderate injury risk ({risk_pct:.1f}%) - monitored closely")

        return ". ".join(reasoning_parts)

    def get_goal_options(self) -> list:
        """Return available fitness goals."""
        return list(self.GOAL_MODIFIERS.keys())