import pandas as pd
import random
import numpy as np
from data.dataset_loader import load_dataset, sample_athletes, simulate_daily_variation
from core.utility import calculate_readiness_score, calculate_expected_utility
from core.risk import calculate_injury_risk
from core.fatigue import calculate_fatigue
from agents.reflex_agent import ReflexAgent
from agents.model_agent import ModelAgent
from agents.goal_agent import GoalAgent
from core.decision import final_decision, generate_explanation

ADVICE_MAP = {
    "Recovery": {
        "do": ["Rest or light active recovery", "Increase hydration", "Sleep 7–9 hours", "Stretching / mobility work"],
        "avoid": ["Intense training", "Overexertion", "Poor sleep habits"],
        "explanation": "High fatigue detected. Recovery is essential to prevent injury."
    },
    "Full Recovery": {
        "do": ["Full rest day", "Prioritise sleep", "Gentle walking or stretching", "Stay well hydrated"],
        "avoid": ["Any strenuous activity", "Skipping meals", "Staying up late"],
        "explanation": "Severe fatigue detected. A complete rest day is strongly recommended."
    },
    "Moderate Training": {
        "do": ["Light cardio (20–30 min)", "Technique and skill drills", "Maintain hydration throughout"],
        "avoid": ["Heavy lifting", "Long-duration high-intensity sessions"],
        "explanation": "Moderate fatigue detected. Controlled training keeps progress without overloading."
    },
    "High Intensity Training": {
        "do": ["Strength or endurance workout", "Push effort levels", "Track performance metrics"],
        "avoid": ["Skipping warm-up", "Neglecting post-session recovery"],
        "explanation": "Low fatigue detected. Athlete is primed for intense training."
    },
}

def generate_advice(decision):
    key = decision if decision in ADVICE_MAP else "Moderate Training"
    return ADVICE_MAP[key]


ACTIVITY_TO_GOAL = {
    'Running': 'build_endurance',
    'Swimming': 'build_endurance',
    'HIIT': 'build_strength',
    'Weight Training': 'build_strength',
    'Cycling': 'build_endurance',
    'Yoga': 'general_fitness',
    'Walking': 'general_fitness',
    'Dancing': 'general_fitness',
    'Basketball': 'build_strength',
    'Football': 'build_strength',
}

def simulate_team_over_days(sport, athletes=5, days=10):
    df = load_dataset("health_fitness_dataset.csv")
    sampled_athletes = sample_athletes(df, athletes, sport)

    team = []

    for athlete_data in sampled_athletes:
        fatigue_history = []
        day_records = []

        for day in range(1, days + 1):
            # Simulate daily variation
            daily_metrics = simulate_daily_variation(athlete_data["metrics"], day)

            # Calculate fatigue
            fatigue = calculate_fatigue(
                sleep_hours=daily_metrics["sleep_hours"],
                heart_rate=daily_metrics["heart_rate"],
                training_load=athlete_data["training_load"],
                stress_level=daily_metrics["stress_level"],
                hydration_level=daily_metrics["hydration_level"],
                daily_steps=daily_metrics["daily_steps"],
                resting_heart_rate=daily_metrics["resting_heart_rate"]
            )
            fatigue_history.append(fatigue)

            # Decision theory layer: readiness + risk + expected utility
            # keeps the original fatigue simulation but adds utility-based reasoning.
            readiness = calculate_readiness_score(
                daily_metrics["sleep_hours"], fatigue, daily_metrics["heart_rate"],
                daily_metrics["stress_level"], daily_metrics["hydration_level"]
            )
            risk = calculate_injury_risk(fatigue, daily_metrics["heart_rate"], daily_metrics["sleep_hours"])
            expected_utility = calculate_expected_utility(readiness["score"], risk["probability"])

            # Agent decisions
            reflex_agent = ReflexAgent()
            reflex_decision = reflex_agent.decide(fatigue, daily_metrics["heart_rate"], daily_metrics["sleep_hours"])

            model_agent = ModelAgent()
            trend = model_agent.analyze_trend(fatigue_history[-3:] if len(fatigue_history) >= 3 else fatigue_history, expected_utility["expected_utility_value"])

            goal = ACTIVITY_TO_GOAL.get(athlete_data["sport"], 'general_fitness')
            goal_agent = GoalAgent()
            goal_result = goal_agent.adjust(
                reflex_decision,
                goal,
                expected_utility["expected_utility_value"],
                risk["probability"]
            )

            # Final decision uses canonical category for safety and utility comparison
            final_dec = final_decision(
                reflex_decision,
                trend,
                goal_result.get("base_decision", reflex_decision),
                expected_utility["expected_utility_value"],
                risk["probability"]
            )

            # Generate explanation
            explanation = generate_explanation(
                reflex_decision,
                trend,
                goal_result,
                expected_utility["expected_utility_value"],
                risk["probability"],
                fatigue
            )

            day_records.append({
                "Day": day,
                "Fatigue": round(fatigue, 2),
                "Readiness": readiness["score"],
                "Risk": risk["percentage"],
                "Expected_Utility": expected_utility["expected_utility_value"],
                "Trend": trend,
                "Decision": final_dec,
                "Explanation": explanation
            })

        latest = day_records[-1]
        advice = generate_advice(latest["Decision"])

        team.append({
            "id": athlete_data["id"],
            "sport": athlete_data["sport"],
            "days": day_records,
            "latest": latest,
            "advice": advice
        })

    return team


def get_team_analysis(n=5):
    """
    Analyze team of n athletes with yesterday vs today fatigue simulation.
    """
    df = load_dataset("health_fitness_dataset.csv")
    sampled_athletes = sample_athletes(df, n)

    team = []

    for athlete_data in sampled_athletes:
        # Use base metrics for "today"
        metrics_today = athlete_data["metrics"]
        fatigue_today = athlete_data["fatigue"]

        # Simulate "yesterday" with variation
        metrics_yest = simulate_daily_variation(metrics_today, -1)  # Use -1 for yesterday
        fatigue_yest = calculate_fatigue(
            sleep_hours=metrics_yest["sleep_hours"],
            heart_rate=metrics_yest["heart_rate"],
            training_load=athlete_data["training_load"],
            stress_level=metrics_yest["stress_level"],
            hydration_level=metrics_yest["hydration_level"],
            daily_steps=metrics_yest["daily_steps"],
            resting_heart_rate=metrics_yest["resting_heart_rate"]
        )

        delta = round(fatigue_today - fatigue_yest, 2)

        # History for trend: [yest_yest approx, yest, today]
        fatigue_yest_yest = fatigue_yest + random.uniform(-0.5, 0.5)
        history = [fatigue_yest_yest, fatigue_yest, fatigue_today]

        # Calculate utility metrics
        readiness = calculate_readiness_score(
            metrics_today["sleep_hours"], fatigue_today, metrics_today["heart_rate"],
            metrics_today["stress_level"], metrics_today["hydration_level"]
        )
        risk = calculate_injury_risk(fatigue_today, metrics_today["heart_rate"], metrics_today["sleep_hours"])
        expected_utility = calculate_expected_utility(readiness["score"], risk["probability"])

        # Agent pipeline
        reflex_agent = ReflexAgent()
        reflex_decision = reflex_agent.decide(fatigue_today, metrics_today["heart_rate"], metrics_today["sleep_hours"])

        model_agent = ModelAgent()
        trend = model_agent.analyze_trend(history, expected_utility["expected_utility_value"])

        goal = ACTIVITY_TO_GOAL.get(athlete_data["sport"], 'general_fitness')
        goal_agent = GoalAgent()
        goal_result = goal_agent.adjust(reflex_decision, goal, expected_utility["expected_utility_value"], risk["probability"])

        recommendation = final_decision(
            reflex_decision,
            trend,
            goal_result.get("base_decision", reflex_decision),
            expected_utility["expected_utility_value"],
            risk["probability"]
        )

        team.append({
            'id': athlete_data["id"],
            'sport': athlete_data["sport"],
            'fatigue_today': round(fatigue_today, 2),
            'fatigue_yesterday': round(fatigue_yest, 2),
            'delta': delta,
            'trend': trend,
            'recommendation': recommendation,
            'goal_decision': goal_result.get("decision", goal_result.get("base_decision", reflex_decision)),
            'readiness': readiness["score"],
            'risk': risk["percentage"],
            'expected_utility': expected_utility["expected_utility_value"]
        })

    return team

