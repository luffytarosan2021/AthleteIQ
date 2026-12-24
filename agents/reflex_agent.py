"""
agents/reflex_agent.py — Immediate fatigue-based decision agent with safety checks.
"""

class ReflexAgent:
    """Immediate fatigue-based decision agent with enhanced safety checks."""

    # Safety thresholds
    FATIGUE_THRESHOLDS = {
        "full_recovery": 11.0,  # Above this: Full Recovery
        "recovery": 8.5,        # Above this: Recovery
        "moderate": 5.0,        # Above this: Moderate Training
        # Below: High Intensity Training
    }

    HR_LIMITS = {
        "critical": 180,  # Above this: Force recovery
        "high": 160,      # Above this: Reduce intensity
        "normal": 140     # Below this: Normal operation
    }

    def decide(self, fatigue_score: float, heart_rate: float = None, sleep_hours: float = None) -> str:
        """
        Make immediate decision based on fatigue score with safety overrides.

        Args:
            fatigue_score: Current fatigue level (0-14)
            heart_rate: Current heart rate (optional safety check)
            sleep_hours: Sleep hours (optional safety check)

        Returns:
            Decision string: "Full Recovery", "Recovery", "Moderate Training", "High Intensity Training"
        """
        # Safety overrides first
        if heart_rate and heart_rate > self.HR_LIMITS["critical"]:
            return "Full Recovery"  # Critical HR - force rest

        if sleep_hours and sleep_hours < 4.0:
            return "Full Recovery"  # Critical sleep deprivation

        if heart_rate and heart_rate > self.HR_LIMITS["high"]:
            # High HR - downgrade intensity
            if fatigue_score > self.FATIGUE_THRESHOLDS["recovery"]:
                return "Full Recovery"
            elif fatigue_score > self.FATIGUE_THRESHOLDS["moderate"]:
                return "Recovery"

        # Standard fatigue-based decision
        if fatigue_score > self.FATIGUE_THRESHOLDS["full_recovery"]:
            return "Full Recovery"
        elif fatigue_score > self.FATIGUE_THRESHOLDS["recovery"]:
            return "Recovery"
        elif fatigue_score > self.FATIGUE_THRESHOLDS["moderate"]:
            return "Moderate Training"
        else:
            return "High Intensity Training"

    def get_safety_warnings(self, fatigue_score: float, heart_rate: float = None, sleep_hours: float = None) -> list:
        """Return list of safety warnings based on current metrics."""
        warnings = []

        if heart_rate and heart_rate > self.HR_LIMITS["critical"]:
            warnings.append(f"Critical heart rate ({heart_rate} bpm) - immediate rest required")

        if sleep_hours and sleep_hours < 4.0:
            warnings.append(f"Critical sleep deprivation ({sleep_hours}h) - full recovery needed")

        if heart_rate and heart_rate > self.HR_LIMITS["high"]:
            warnings.append(f"Elevated heart rate ({heart_rate} bpm) - intensity reduced")

        if fatigue_score > self.FATIGUE_THRESHOLDS["full_recovery"]:
            warnings.append(f"Severe fatigue ({fatigue_score:.1f}) - full recovery recommended")

        return warnings