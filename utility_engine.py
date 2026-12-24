"""
utility_engine.py — Utility-Based Decision System for Athlete Training
=======================================================================

AI Concept: UTILITY THEORY
--------------------------
In AI, a Utility Function maps a state of the world to a real number
representing how "desirable" that state is for the agent.

    U(state) → real number

Here the "state" is the athlete's current physical condition described
by five measurable features.  The utility value (readiness score) tells
the system how ready the athlete is to train — higher is better.

This is the foundation for every downstream decision (training
intensity, expected utility, risk adjustment, etc.).
"""


# ── Weights ──────────────────────────────────────────────────
# Each weight represents how much that factor matters in the
# overall readiness.  Weights sum to 1.0 so the final score
# stays on a 0-100 scale.
#
# AI Concept: MULTI-ATTRIBUTE UTILITY
# When a decision depends on several attributes, we assign a
# weight (importance) to each and combine them linearly:
#   U(x) = w1·u1(x1) + w2·u2(x2) + … + wn·un(xn)

WEIGHTS = {
    "sleep":      0.25,   # Sleep is a top recovery factor
    "fatigue":    0.25,   # Fatigue directly limits performance
    "heart_rate": 0.20,   # Elevated HR signals cardiovascular stress
    "stress":     0.15,   # Mental stress affects readiness
    "hydration":  0.15,   # Dehydration impairs both body and mind
}


def _normalize(value, min_val, max_val):
    """
    Normalize a raw value into the 0-1 range.

    AI Concept: FEATURE NORMALIZATION
    ----------------------------------
    Different inputs live on different scales (sleep is 0-12 hours,
    heart rate is 40-200 bpm).  Normalization maps every feature to
    the same [0, 1] interval so that weights are meaningful and one
    feature doesn't dominate simply because its numbers are bigger.

    Formula:  normalized = (value - min) / (max - min)
              clamped to [0, 1]
    """
    if max_val == min_val:
        return 0.0
    normalized = (value - min_val) / (max_val - min_val)
    return max(0.0, min(1.0, normalized))           # clamp to [0, 1]


def calculate_readiness_score(
    sleep_hours: float,
    fatigue_level: float,
    heart_rate: float,
    stress_level: float,
    hydration_level: float,
) -> dict:
    """
    Calculate how ready an athlete is to train (0-100).

    AI Concept: UTILITY FUNCTION
    -----------------------------
    This function IS the utility function of our agent.  It takes the
    current "state" (the athlete's five metrics) and returns a single
    number — the utility — that later modules use to pick an action.

    Parameters
    ----------
    sleep_hours     : float  — hours of sleep last night      (range: 0-12)
    fatigue_level   : float  — current fatigue score           (range: 0-14, from data.py)
    heart_rate      : float  — average/resting heart rate bpm  (range: 40-200)
    stress_level    : float  — self-reported stress            (range: 1-10)
    hydration_level : float  — liters of water consumed today  (range: 0-5)

    Returns
    -------
    dict with:
        score        : float  — readiness score 0-100
        label        : str    — human-friendly label
        components   : dict   — per-factor normalized value and weighted contribution
    """

    # ── Step 1: Normalize each input to 0-1 ──────────────────
    # "Direct" factors  → higher raw value = higher readiness
    # "Inverse" factors → higher raw value = LOWER readiness,
    #                      so we flip them:  score = 1 - normalized

    sleep_norm = _normalize(sleep_hours, 0, 12)         # more sleep → better
    fatigue_norm = 1 - _normalize(fatigue_level, 0, 14) # INVERSE: less fatigue → better
    hr_norm = 1 - _normalize(heart_rate, 40, 200)       # INVERSE: lower HR → better
    stress_norm = 1 - _normalize(stress_level, 1, 10)   # INVERSE: lower stress → better
    hydration_norm = _normalize(hydration_level, 0, 5)  # more water → better

    # ── Step 2: Apply weights (Multi-Attribute Utility) ──────
    #
    #   U = Σ  wᵢ · uᵢ
    #
    # Each "uᵢ" is the normalized score for factor i and "wᵢ" is
    # that factor's weight from the WEIGHTS dict above.

    weighted = {
        "sleep":      sleep_norm      * WEIGHTS["sleep"],
        "fatigue":    fatigue_norm    * WEIGHTS["fatigue"],
        "heart_rate": hr_norm         * WEIGHTS["heart_rate"],
        "stress":     stress_norm     * WEIGHTS["stress"],
        "hydration":  hydration_norm  * WEIGHTS["hydration"],
    }

    # Sum the weighted scores → value between 0 and 1
    raw_utility = sum(weighted.values())

    # ── Step 3: Scale to 0-100 ───────────────────────────────
    score = round(raw_utility * 100, 1)

    # ── Step 4: Map to a human-readable label ────────────────
    # AI Concept: ACTION SELECTION
    # The agent uses the utility value to pick a qualitative
    # action category.  This is the simplest form of decision-
    # making: threshold-based mapping.

    if score >= 75:
        label = "Excellent — ready for high-intensity training"
    elif score >= 55:
        label = "Good — moderate training recommended"
    elif score >= 35:
        label = "Fair — light training or active recovery"
    else:
        label = "Low — rest and recovery recommended"

    # ── Step 5: Build a transparent breakdown ────────────────
    # AI Concept: EXPLAINABILITY
    # A good AI system should be able to explain WHY it made a
    # decision.  We return each factor's contribution so the
    # athlete (and the frontend) can see what's helping or
    # hurting their readiness.

    components = {
        "sleep": {
            "normalized": round(sleep_norm, 3),
            "weight": WEIGHTS["sleep"],
            "contribution": round(weighted["sleep"] * 100, 1),
        },
        "fatigue": {
            "normalized": round(fatigue_norm, 3),
            "weight": WEIGHTS["fatigue"],
            "contribution": round(weighted["fatigue"] * 100, 1),
        },
        "heart_rate": {
            "normalized": round(hr_norm, 3),
            "weight": WEIGHTS["heart_rate"],
            "contribution": round(weighted["heart_rate"] * 100, 1),
        },
        "stress": {
            "normalized": round(stress_norm, 3),
            "weight": WEIGHTS["stress"],
            "contribution": round(weighted["stress"] * 100, 1),
        },
        "hydration": {
            "normalized": round(hydration_norm, 3),
            "weight": WEIGHTS["hydration"],
            "contribution": round(weighted["hydration"] * 100, 1),
        },
    }

    return {
        "score": score,
        "label": label,
        "components": components,
    }



# =============================================================================
# PART 2 — HEURISTIC INJURY-RISK ESTIMATE
# =============================================================================
#
# AI Concept: PROBABILISTIC RISK MODELLING IN DECISION-MAKING
# -----------------------------------------------------------
# This hand-written score is used as the P(injury) input in the project's
# expected-utility calculation. It is a heuristic estimate, not a calibrated
# probability or a clinically validated injury prediction.
#
#   EU = P(safe) × Benefit  −  P(injury) × Cost
#
# The three inputs are combined as a weighted sum of normalized signals and
# clamped to the existing range. The output's probability-like shape does
# not make it medically calibrated.

# ── Risk factor weights ───────────────────────────────────────
# Sum = 1.0 → raw risk stays on [0, 1] before clamping.
# Fatigue carries the largest share because chronic overload is the
# primary driver of overuse injuries.

RISK_WEIGHTS = {
    "fatigue":    0.50,   # dominant factor — accumulated tissue stress
    "heart_rate": 0.30,   # cardiovascular overload indicator
    "sleep":      0.20,   # sleep deprivation degrades neuromuscular control
}

# ── Thresholds used for explanation labels ────────────────────
_RISK_LABELS = [
    (0.75, "Critical"),
    (0.50, "High"),
    (0.30, "Moderate"),
    (0.00, "Low"),
]


def calculate_injury_risk(
    fatigue_level: float,
    heart_rate: float,
    sleep_hours: float,
) -> dict:
    """
    Calculate a heuristic injury-risk score (0–1) from current inputs.

    This value is not calibrated against injury outcomes and is not a
    clinically validated prediction. It is used as a project-level input to
    expected-utility calculations.

    AI Concept: RISK AS PROBABILITY IN EXPECTED UTILITY
    ----------------------------------------------------
    Expected Utility theory requires knowing the probability of each
    outcome.  This function produces P(injury) — a number from 0
    (no risk) to 1 (certain injury).

    The formula is deliberately linear and interpretable so you can
    explain every point of risk to a coach or student:

        risk = Σ  wᵢ · rᵢ          (weighted sum of normalised risks)

    where each  rᵢ ∈ [0, 1]  is how "bad" that factor looks.

    Parameters
    ----------
    fatigue_level : float — current fatigue score  (range: 1-10)
    heart_rate    : float — heart rate in bpm       (range: 40-200)
    sleep_hours   : float — hours of sleep last night (range: 0-12)

    Returns
    -------
    dict with:
        probability  : float       — injury risk  0.0 – 1.0
        percentage   : float       — same value as a percentage (0-100)
        level        : str         — "Low" / "Moderate" / "High" / "Critical"
        factors      : dict        — per-factor risk contribution
        explanation  : list[str]   — plain-English sentences, worst factor first
    """

    # ── Step 1: Normalise each factor into a 0-1 RISK signal ──
    #
    # For fatigue and heart rate, higher value = higher risk → direct norm.
    # For sleep, lower value = higher risk → INVERSE norm (1 - norm).
    #
    # AI Concept: MONOTONE RISK FUNCTIONS
    # A risk factor is monotone increasing if more of it means more
    # danger, and monotone decreasing (inverted) if less of it means
    # more danger.  Choosing the right direction is a domain-knowledge
    # decision, not a learned one.

    fatigue_risk = _normalize(fatigue_level, 1, 10)         # high fatigue  → high risk
    hr_risk      = _normalize(heart_rate,    40, 200)       # high HR       → high risk
    sleep_risk   = 1 - _normalize(sleep_hours, 0, 12)       # low sleep     → high risk

    # ── Step 2: Weighted sum → raw probability ─────────────────
    #
    #   P(injury) ≈ w_fatigue · r_fatigue
    #             + w_hr      · r_hr
    #             + w_sleep   · r_sleep

    raw_risk = (
        RISK_WEIGHTS["fatigue"]    * fatigue_risk +
        RISK_WEIGHTS["heart_rate"] * hr_risk      +
        RISK_WEIGHTS["sleep"]      * sleep_risk
    )

    # ── Step 3: Clamp to valid probability range [0, 1] ────────
    # The weighted sum can theoretically hit exactly 0 or 1 at the
    # input extremes.  We add a small safety margin so the model
    # never reports "zero risk" or "certain injury" — both are
    # overconfident for a simple rule-based system.

    probability = round(max(0.02, min(0.95, raw_risk)), 3)
    percentage  = round(probability * 100, 1)

    # ── Step 4: Assign a qualitative risk level ────────────────
    level = next(lbl for threshold, lbl in _RISK_LABELS if probability >= threshold)

    # ── Step 5: Per-factor breakdown ───────────────────────────
    # AI Concept: FACTOR ATTRIBUTION
    # This lets the agent (and the user) see which factor is driving
    # the risk estimate — crucial for explainability and for deciding
    # which behaviour to change first.

    factors = {
        "fatigue": {
            "raw_value":    fatigue_level,
            "risk_signal":  round(fatigue_risk, 3),   # 0=safe, 1=dangerous
            "weight":       RISK_WEIGHTS["fatigue"],
            "contribution": round(RISK_WEIGHTS["fatigue"] * fatigue_risk, 3),
        },
        "heart_rate": {
            "raw_value":    heart_rate,
            "risk_signal":  round(hr_risk, 3),
            "weight":       RISK_WEIGHTS["heart_rate"],
            "contribution": round(RISK_WEIGHTS["heart_rate"] * hr_risk, 3),
        },
        "sleep": {
            "raw_value":    sleep_hours,
            "risk_signal":  round(sleep_risk, 3),
            "weight":       RISK_WEIGHTS["sleep"],
            "contribution": round(RISK_WEIGHTS["sleep"] * sleep_risk, 3),
        },
    }

    # ── Step 6: Generate plain-English explanation ─────────────
    # Sort factors by their contribution (worst first) so the most
    # impactful issue is always mentioned first.

    ranked = sorted(factors.items(), key=lambda x: x[1]["contribution"], reverse=True)
    explanation = []

    for name, info in ranked:
        contrib_pct = round(info["contribution"] * 100, 1)

        if name == "fatigue":
            if info["risk_signal"] > 0.7:
                explanation.append(
                    f"Fatigue is very high ({fatigue_level}/10), contributing "
                    f"{contrib_pct}% to injury risk — tissue overload is likely."
                )
            elif info["risk_signal"] > 0.4:
                explanation.append(
                    f"Fatigue is elevated ({fatigue_level}/10), adding {contrib_pct}% risk."
                )
            else:
                explanation.append(
                    f"Fatigue is manageable ({fatigue_level}/10), low contribution ({contrib_pct}%)."
                )

        elif name == "heart_rate":
            if info["risk_signal"] > 0.6:
                explanation.append(
                    f"Heart rate is high ({heart_rate} bpm), adding {contrib_pct}% risk — "
                    f"cardiovascular strain is elevated."
                )
            elif info["risk_signal"] > 0.3:
                explanation.append(
                    f"Heart rate is slightly elevated ({heart_rate} bpm), "
                    f"contributing {contrib_pct}% to risk."
                )
            else:
                explanation.append(
                    f"Heart rate is normal ({heart_rate} bpm), minimal risk contribution ({contrib_pct}%)."
                )

        elif name == "sleep":
            if info["risk_signal"] > 0.6:
                explanation.append(
                    f"Sleep is critically low ({sleep_hours}h), adding {contrib_pct}% risk — "
                    f"impaired recovery and neuromuscular control."
                )
            elif info["risk_signal"] > 0.3:
                explanation.append(
                    f"Sleep is below optimal ({sleep_hours}h), contributing {contrib_pct}% to risk."
                )
            else:
                explanation.append(
                    f"Sleep is adequate ({sleep_hours}h), low risk contribution ({contrib_pct}%)."
                )

    return {
        "probability": probability,
        "percentage":  percentage,
        "level":       level,
        "factors":     factors,
        "explanation": explanation,
    }


# =============================================================================
# PART 3 — EXPECTED UTILITY
# =============================================================================
#
# AI Concept: EXPECTED UTILITY THEORY
# -----------------------------------
# Expected Utility Theory states that an agent making decisions under
# uncertainty should choose the action that maximizes the expected value
# of its utility. 
#
# Formula:
#   EU = P(safe) × U(benefit) - P(injury) × U(cost)
#
# This allows the AI to weigh the potential upside (training adaptation)
# against the potential downside (injury severity).

def calculate_expected_utility(
    readiness_score: float, 
    injury_risk: float
) -> dict:
    """
    Calculate Expected Utility to balance training benefit against injury risk.
    
    Parameters
    ----------
    readiness_score : float  — current state utility (0-100)
    injury_risk     : float  — probability of injury (0-1)
    
    Returns
    -------
    dict with:
        expected_utility_value : float  — the calculated EU (-100 to 100)
        recommended_intensity  : str    — "High", "Moderate", "Recovery"
        explanation            : str    — How the decision was reached
        components             : dict   — For explainability UI
    """

    # ── Step 1: Define Benefit and Cost ──────────────────────────
    # Benefit: We assume the benefit of training is directly proportional
    # to how ready the athlete is (0-100).
    benefit = readiness_score
    
    # Cost: The cost of an injury is a fixed high penalty. We set it to 100,
    # meaning an injury negates the maximum possible training benefit.
    cost = 100.0

    # ── Step 2: Expected Utility Formula ─────────────────────────
    p_injury = injury_risk
    p_safe = 1.0 - p_injury

    # Expected Utility = (1 - injury_risk) * benefit - (injury_risk * cost)
    eu = (p_safe * benefit) - (p_injury * cost)
    expected_utility = round(eu, 1)

    # ── Step 3: Map Expected Utility to Intensity Decision ───────
    # Action Selection: Map the theoretical EU to a physical recommendation.
    if expected_utility >= 50:
        recommended_intensity = "High"
    elif expected_utility >= 20:
        recommended_intensity = "Moderate"
    else:
        recommended_intensity = "Recovery"

    # ── Step 4: Generate an Explainable Output ───────────────────
    exp_parts = []
    if expected_utility > 50:
        exp_parts.append(f"Expected Utility is high ({expected_utility}).")
        exp_parts.append(f"Strong readiness ({benefit}) and low injury risk ({p_injury * 100:.1f}%) make High Intensity the optimal choice.")
    elif expected_utility > 0:
        exp_parts.append(f"Expected Utility is positive ({expected_utility}).")
        exp_parts.append(f"Benefits outweigh risks, but Moderate Intensity is chosen to manage the {p_injury * 100:.1f}% risk of injury.")
    else:
        exp_parts.append(f"Expected Utility is dangerously low or negative ({expected_utility}).")
        exp_parts.append(f"The {p_injury * 100:.1f}% risk of injury outstrips the training benefit ({benefit}).")
        exp_parts.append("Recovery is strongly recommended.")
        
    explanation = " ".join(exp_parts)

    return {
        "expected_utility_value": expected_utility,
        "recommended_intensity": recommended_intensity,
        "explanation": explanation,
        "components": {
            "benefit": round(benefit, 1),
            "cost": round(cost, 1),
            "p_safe": round(p_safe, 3),
            "p_injury": round(p_injury, 3),
            "positive_term": round(p_safe * benefit, 1),
            "negative_term": round(p_injury * cost, 1)
        }
    }


# =============================================================================
# PART 4 — RISK ATTITUDE
# =============================================================================
#
# AI Concept: RISK ATTITUDES IN UTILITY THEORY
# --------------------------------------------
# Even when two agents face the exact same probabilities and expected
# utilities, they may make different decisions based on their risk
# attitude (a parameter in their utility function).
#
# - Risk-Averse: Prefers certainty. Will accept a lower expected payoff
#   to avoid a potential loss (injury).
# - Risk-Seeking: Prefers high-variance outcomes. Will accept more risk
#   for a chance at a higher payoff.
# - Risk-Neutral: Decides purely on mathematical expected value.

def apply_risk_attitude(
    risk_type: str,
    current_recommendation: str
) -> dict:
    """
    Adjust training recommendations based on the athlete's risk profile.
    
    Parameters
    ----------
    risk_type              : str  — "risk_averse", "risk_neutral", "risk_seeking"
    current_recommendation : str  — "High", "Moderate", "Recovery"
    
    Returns
    -------
    dict with:
        updated_recommendation : str — the new intensity 
        explanation            : str — why it changed
    """
    
    # ── Step 1: Define Intensity Hierarchy ───────────────────────
    levels = ["Recovery", "Moderate", "High"]
    
    try:
        current_index = levels.index(current_recommendation)
    except ValueError:
        # Fallback if an unknown intensity is passed
        return {
            "updated_recommendation": current_recommendation,
            "explanation": f"Unknown intensity '{current_recommendation}', no adjustment made."
        }
        
    # ── Step 2: Apply Shift Based on Risk Attitude ───────────────
    new_index = current_index
    explanation = ""
    
    if risk_type == "risk_averse":
        new_index = max(0, current_index - 1)
        if new_index < current_index:
            explanation = f"Risk-averse attitude shifts intensity down from {current_recommendation} to {levels[new_index]} to prioritize safety."
        else:
            explanation = f"Already at minimum intensity ({levels[new_index]}), no further reduction possible."
            
    elif risk_type == "risk_seeking":
        new_index = min(len(levels) - 1, current_index + 1)
        if new_index > current_index:
            explanation = f"Risk-seeking attitude shifts intensity up from {current_recommendation} to {levels[new_index]} to prioritize gains."
        else:
            explanation = f"Already at maximum intensity ({levels[new_index]}), no further increase possible."
            
    elif risk_type == "risk_neutral":
        explanation = f"Risk-neutral attitude accepts the expected utility baseline ({current_recommendation}) without adjustments."
        
    else:
        explanation = f"Unknown risk type '{risk_type}', defaulting to {current_recommendation}."
        
    return {
        "updated_recommendation": levels[new_index],
        "explanation": explanation
    }


# =============================================================================
# PART 5 — REWARD FUNCTION
# =============================================================================
#
# AI Concept: REWARD DESIGN
# -------------------------
# A Reward Function specifies what the agent should accomplish. It maps
# the agent's state and action to a single number (the reward).
#
# In AI training (like Reinforcement Learning), the agent's goal is to
# maximize the total reward over time.
#
# - Positve Rewards (+): Given for safe or optimal behaviors.
# - Negative Rewards (-): Also called penalties, given for risky or
#   sub-optimal behaviors.
#
# A good reward function aligns the agent's incentives with the designer's
# goals (in this case, safe and effective training).

def evaluate_reward(
    fatigue_level: float,
    recommendation: str,
    injury_risk: float
) -> dict:
    """
    Evaluate the quality of a training decision (Reward vs Penalty).
    
    Parameters
    ----------
    fatigue_level  : float  — current fatigue (0-14)
    recommendation : str    — "High", "Moderate", or "Recovery"
    injury_risk    : float  — probability of injury (0-1)
    
    Returns
    -------
    dict with:
        reward_score : float — the reward value (positive or negative)
        explanation  : str   — plain-English reasoning
    """
    
    reward = 0.0
    penalties = []
    bonuses = []
    
    # ── 1. Penalize Unsafe Decisions (Cost of Risk) ────────────
    
    # Penalty for High Intensity when Fatigue is high (>8)
    if recommendation == "High" and fatigue_level > 8:
        penalty = -20.0
        reward += penalty
        penalties.append(f"assigned High intensity while fatigue was high ({fatigue_level})")
        
    # Penalty for High Intensity when Injury Risk is high (>0.6)
    if recommendation == "High" and injury_risk > 0.6:
        penalty = -15.0
        reward += penalty
        penalties.append(f"assigned High intensity despite high risk ({round(injury_risk*100)}%)")
        
    # ── 2. Reward Safe Decisions (Optimal Behavior) ────────────
    
    # Reward for Recovery when Fatigue is high (>8)
    if recommendation == "Recovery" and fatigue_level > 8:
        bonus = 15.0
        reward += bonus
        bonuses.append("correctly prioritized recovery during high fatigue")
        
    # Reward for Moderate when Risk is moderate (0.3 - 0.6)
    if recommendation == "Moderate" and 0.3 <= injury_risk <= 0.6:
        bonus = 10.0
        reward += bonus
        bonuses.append("appropriately chose moderate intensity for moderate risk")

    # ── 3. Final Explanation ──────────────────────────────────
    explanation_parts = []
    if reward > 0:
        explanation_parts.append(f"Good decision (Reward: +{reward}).")
        explanation_parts.append(f"The system {', and '.join(bonuses)}.")
    elif reward < 0:
        explanation_parts.append(f"Unsafe decision (Penalty: {reward}).")
        explanation_parts.append(f"The agent {', and '.join(penalties)}.")
    else:
        explanation_parts.append("Neutral decision (Reward: 0.0).")
        explanation_parts.append("The decision was safe but did not trigger specific optimality bonuses.")
        
    return {
        "reward_score": reward,
        "explanation": " ".join(explanation_parts)
    }


# =============================================================================
# PART 6 — SAFETY CONSTRAINTS
# =============================================================================
#
# AI Concept: SAFETY AND ETHICS CONSTRAINTS
# ----------------------------------------
# In autonomous systems, safety constraints are "hard rules" that override
# any utility-based optimization. Even if training has a high expected utility,
# it must be stopped if it violates a safety boundary.
#
# This represents the "Ethical AI" layer — ensuring the system does not
# harm the human it is supposed to assist.

def enforce_safety_constraints(
    heart_rate: float,
    fatigue_level: float
) -> dict:
    """
    Check for hard safety limits and return overrides or warnings.
    
    Parameters
    ----------
    heart_rate    : float — pulse in bpm
    fatigue_level : float — fatigue score (0-14)
    
    Returns
    -------
    dict with:
        action   : str  — "STOP TRAINING", "FORCE RECOVERY", or None
        warnings : list — warning messages
    """
    
    action = None
    warnings = []
    
    # ── 1. Hard Stops (Overrides) ─────────────────────────────
    # Rules: HR > 180 or Fatigue > 12
    if heart_rate > 180:
        action = "STOP TRAINING"
        
    if fatigue_level > 12:
        # Fatigue stop takes priority or complements HR stop
        action = "FORCE RECOVERY"
        
    # ── 2. Warnings (Soft Constraints) ────────────────────────
    # Rules: HR > 150 or Fatigue > 9
    if heart_rate > 150:
        warnings.append("Warning: Heart rate is elevated (>150 bpm).")
        
    if fatigue_level > 9:
        warnings.append("Warning: Fatigue level is reaching high levels (>9).")

    return {
        "action": action,
        "warnings": warnings
    }


# =============================================================================
# PART 7 — AGENT ARCHITECTURE MAPPING
# =============================================================================
#
# AI Concept: HIERARCHICAL DECISION STRUCTURE
# ------------------------------------------
# We map our functions to a classic AI agent taxonomy. This makes the system
# modular and explainable.

class SimpleReflexAgent:
    """
    Logic: Condition-Action Rules.
    Role: Monitors safety and provides immediate 'STOP' signals.
    """
    def process(self, heart_rate, fatigue_level):
        return enforce_safety_constraints(heart_rate, fatigue_level)

class ModelBasedAgent:
    """
    Logic: Uses internal state (history) to understand trends.
    Role: Calculates readiness and injury risk based on current + historical context.
    """
    def process(self, sleep, fatigue, hr, stress, hydration):
        readiness = calculate_readiness_score(sleep, fatigue, hr, stress, hydration)
        risk = calculate_injury_risk(fatigue, hr, sleep)
        return readiness, risk

class GoalBasedAgent:
    """
    Logic: Aligns decisions with a specific end goal (Utility maximization).
    Role: Calculates Expected Utility and adjusts for Risk Attitude to find the best action.
    """
    def process(self, readiness_score, injury_risk, risk_type, goal):
        # 1. Start with base expected utility
        eu_data = calculate_expected_utility(readiness_score, injury_risk)
        
        # 2. Adjust for risk attitude
        final_data = apply_risk_attitude(risk_type, eu_data['recommended_intensity'])
        
        # 3. Align with specific goal (e.g. Strength vs Endurance)
        # Note: In a full system, 'goal' would shift the utility weights or costs.
        return {
            "base_utility": eu_data,
            "final_decision": final_data,
            "goal_alignment": f"Decision optimized for '{goal}' goal."
        }


# ─── Quick demo (The Complete Agentic Loop) ──────────────────────────
if __name__ == "__main__":
    print("-" * 60)
    print("  AGENTIC SPORTS AI: FULL DECISION LOOP")
    print("-" * 60)

    # 1. INPUT STATE
    print("\n[STEP 1] INPUT STATE:")
    athlete_data = {
        "name": "Arjun",
        "sleep": 6.5,
        "fatigue": 9.0,
        "hr": 165,
        "stress": 7,
        "hydration": 1.5,
        "risk_type": "risk_averse",
        "goal": "build_strength"
    }
    for k, v in athlete_data.items(): print(f"  {k:<10}: {v}")

    # 2. REFLEX AGENT (Safety Check)
    print("\n[STEP 2] REFLEX AGENT (Safety Check):")
    reflex = SimpleReflexAgent()
    safety = reflex.process(athlete_data["hr"], athlete_data["fatigue"])
    
    if safety["action"]:
        print(f"  !!! SAFETY TRIGGERED: {safety['action']} !!!")
        for w in safety["warnings"]: print(f"    - {w}")
    else:
        print("  Status: Within safe boundaries.")
        if safety["warnings"]:
            for w in safety["warnings"]: print(f"    - {w}")
        else:
            print("  Status: No safety warnings.")

    # 3. MODEL-BASED AGENT (Contextual Assessment)
    print("\n[STEP 3] MODEL-BASED AGENT (Assessment):")
    model_agent = ModelBasedAgent()
    readiness, risk = model_agent.process(
        athlete_data["sleep"], athlete_data["fatigue"], 
        athlete_data["hr"], athlete_data["stress"], 
        athlete_data["hydration"]
    )
    print(f"  Readiness Score : {readiness['score']}/100")
    print(f"  Injury Risk     : {risk['percentage']}% ({risk['level']})")

    # 4. GOAL-BASED AGENT (Optimization)
    print("\n[STEP 4] GOAL-BASED AGENT (Optimization):")
    goal_agent = GoalBasedAgent()
    decision_loop = goal_agent.process(
        readiness['score'], risk['probability'], 
        athlete_data["risk_type"], athlete_data["goal"]
    )
    
    final_intensity = decision_loop['final_decision']['updated_recommendation']
    
    # Check if Reflex Agent already mandated a stop
    if safety["action"]:
        final_intensity = safety["action"]
        print(f"  Note: Final decision overridden by Reflex Agent safety rules.")

    print(f"  Base Rec        : {decision_loop['base_utility']['recommended_intensity']}")
    print(f"  Risk Adjustment : {decision_loop['final_decision']['explanation']}")
    print(f"  Goal Status     : {decision_loop['goal_alignment']}")
    print(f"\n  >>> FINAL DECISION: {final_intensity.upper()} <<<")

    # 5. REWARD (Decision Evaluation)
    print("\n[STEP 5] REWARD (Evaluation):")
    reward_eval = evaluate_reward(athlete_data["fatigue"], final_intensity, risk['probability'])
    print(f"  Reward Score    : {reward_eval['reward_score']}")
    print(f"  Explanation     : {reward_eval['explanation']}")
    print("\n" + "=" * 60 + "\n")
