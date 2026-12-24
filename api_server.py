"""
api_server.py — Flask REST API for the Coach Dashboard
========================================================
Exposes 4 endpoints that wrap the existing agent pipeline.
Run with:  python3 api_server.py
"""

import os
import sys
import json
import math
import random
from pathlib import Path

# ── Make project root importable ─────────────────────────────────
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from flask import Flask, jsonify, request
from flask_cors import CORS
from dotenv import load_dotenv
import pandas as pd

load_dotenv()

# ── Import existing modules ────────────────────────────────────────
from core.fatigue import calculate_fatigue
from utility_engine import (
    calculate_readiness_score,
    calculate_injury_risk,
    calculate_expected_utility,
    apply_risk_attitude,
    evaluate_reward,
    enforce_safety_constraints,
)
from agents.reflex_agent import ReflexAgent
from agents.goal_agent import GoalAgent

app = Flask(__name__)
CORS(
    app,
    resources={
        r"/api/*": {
            "origins": ["http://localhost:5500", "http://127.0.0.1:5500"]
        }
    },
)

# ── Load dataset once at startup ───────────────────────────────────
CSV_PATH = ROOT / "health_fitness_dataset.csv"
_df: pd.DataFrame = pd.DataFrame()

ATHLETE_NAMES = {1: "Athlete Alpha", 2: "Athlete Beta", 3: "Athlete Gamma"}
ATHLETE_SPORTS = {1: "Endurance", 2: "Strength", 3: "Mixed"}
MAX_CHAT_HISTORY_MESSAGES = 10
MAX_CHAT_HISTORY_MESSAGE_CHARS = 4000
MAX_CHAT_HISTORY_TOTAL_CHARS = 16000
MAX_CHAT_QUERY_CHARS = 2000


def load_data():
    global _df
    if _df.empty:
        _df = pd.read_csv(CSV_PATH)
        _df["date"] = pd.to_datetime(_df["date"])
        _df = _df[_df["participant_id"].isin([1, 2, 3])].copy()
        _df.sort_values(["participant_id", "date"], inplace=True)
        _df.reset_index(drop=True, inplace=True)
    return _df


def athlete_df(athlete_id: int) -> pd.DataFrame:
    df = load_data()
    return df[df["participant_id"] == athlete_id].copy()


def compute_metrics_for_row(row) -> dict:
    """Run the full agent pipeline for one CSV row."""
    intensity_map = {"Low": 3, "Medium": 6, "High": 9}
    training_load = intensity_map.get(str(row.get("intensity", "Medium")), 6)

    sleep = float(row.get("hours_sleep", 7.0))
    hr = float(row.get("avg_heart_rate", 100.0))
    rhr = float(row.get("resting_heart_rate", 70.0))
    stress = float(row.get("stress_level", 5.0))
    hydration = float(row.get("hydration_level", 2.0))
    steps = int(row.get("daily_steps", 8000))

    fatigue = calculate_fatigue(
        sleep_hours=sleep,
        heart_rate=hr,
        training_load=training_load,
        stress_level=stress,
        hydration_level=hydration,
        daily_steps=steps,
        resting_heart_rate=rhr,
    )

    readiness = calculate_readiness_score(sleep, fatigue, hr, stress, hydration)
    risk = calculate_injury_risk(fatigue, hr, sleep)

    return {
        "fatigue": round(fatigue, 2),
        "readiness": readiness,
        "risk": risk,
        "sleep": sleep,
        "heart_rate": hr,
        "resting_heart_rate": rhr,
        "stress": stress,
        "hydration": hydration,
        "steps": steps,
        "training_load": training_load,
        "intensity": str(row.get("intensity", "Medium")),
        "activity_type": str(row.get("activity_type", "Running")),
        "calories_burned": float(row.get("calories_burned", 0)),
    }


# ── Endpoints ──────────────────────────────────────────────────────

@app.route("/api/athletes", methods=["GET"])
def get_athletes():
    """Return all 3 athletes with their latest metrics."""
    athletes = []
    for aid in [1, 2, 3]:
        adf = athlete_df(aid)
        if adf.empty:
            continue
        row = adf.iloc[-1]
        m = compute_metrics_for_row(row)
        athletes.append({
            "id": aid,
            "name": ATHLETE_NAMES[aid],
            "sport": ATHLETE_SPORTS[aid],
            "latest_date": str(row["date"].date()),
            "fatigue_score": m["fatigue"],
            "readiness_score": m["readiness"]["score"],
            "readiness_label": m["readiness"]["label"],
            "injury_risk_pct": m["risk"]["percentage"],
            "injury_risk_level": m["risk"]["level"],
            "activity_type": m["activity_type"],
        })
    return jsonify({"athletes": athletes})


@app.route("/api/athlete/<int:athlete_id>/analysis", methods=["GET", "POST"])
def get_analysis(athlete_id):
    """Full agent pipeline analysis, optionally using unsaved form overrides."""
    overrides = None
    if request.method == "POST":
        body = request.get_json(silent=True)
        overrides, validation_error = _validate_analysis_overrides(body)
        if validation_error:
            return jsonify({"error": validation_error}), 400
    payload, error = _build_analysis_payload(
        athlete_id,
        request.args.get("goal", "general_fitness"),
        request.args.get("risk_type", "risk_neutral"),
        metric_overrides=overrides,
    )
    if error:
        return jsonify(error), 404
    return jsonify(payload)


def _build_analysis_payload(athlete_id, goal="general_fitness", risk_type="risk_neutral", metric_overrides=None):
    """Build the deterministic analysis payload shared by API and chat."""
    if athlete_id not in [1, 2, 3]:
        return None, {"error": "Unknown athlete"}

    adf = athlete_df(athlete_id)
    if adf.empty:
        return None, {"error": "No data"}

    row = adf.iloc[-1]
    if metric_overrides:
        row = row.copy()
        dataset_fields = {
            "hours_sleep": "hours_sleep",
            "avg_heart_rate": "avg_heart_rate",
            "resting_heart_rate": "resting_heart_rate",
            "stress_level": "stress_level",
            "hydration_level": "hydration_level",
            "daily_steps": "daily_steps",
            "intensity": "intensity",
        }
        for request_field, dataset_field in dataset_fields.items():
            if request_field in metric_overrides:
                row[dataset_field] = metric_overrides[request_field]
    m = compute_metrics_for_row(row)

    # ── Agent pipeline ─────────────────────────────────────────────
    # 1. Reflex agent
    reflex = ReflexAgent()
    base_decision = reflex.decide(
        m["fatigue"], heart_rate=m["heart_rate"], sleep_hours=m["sleep"]
    )
    safety_warnings = reflex.get_safety_warnings(
        m["fatigue"], heart_rate=m["heart_rate"], sleep_hours=m["sleep"]
    )

    # 2. Goal agent
    goal_agent = GoalAgent()
    # GoalAgent compares this value against goal-specific expected-utility
    # thresholds, so pass the calculated utility rather than readiness.
    eu = calculate_expected_utility(m["readiness"]["score"], m["risk"]["probability"])
    goal_result = goal_agent.adjust(
        base_decision,
        goal,
        expected_utility=eu["expected_utility_value"],
        injury_risk=m["risk"]["probability"],
    )

    # 3. Risk attitude adjustment (reported separately from the goal result)
    risk_adj = apply_risk_attitude(risk_type, eu["recommended_intensity"])

    # 4. Reward evaluation
    reward = evaluate_reward(m["fatigue"], eu["recommended_intensity"], m["risk"]["probability"])

    # 5. Safety constraints
    safety = enforce_safety_constraints(m["heart_rate"], m["fatigue"])

    # Hard-stop rules must take precedence over goal/utility optimization.
    # Both existing hard-stop actions map to the established recovery label
    # used by the dashboard API; no thresholds are changed here.
    final_recommendation = (
        "Full Recovery" if safety["action"] is not None else goal_result["decision"]
    )

    # ── Nutrition tips ─────────────────────────────────────────────
    nutrition_tips = _nutrition_tips(m["calories_burned"], m["hydration"], m["activity_type"])

    return {
        "athlete_id": athlete_id,
        "name": ATHLETE_NAMES[athlete_id],
        "date": str(row["date"].date()),
        "metrics": {
            "fatigue_score": m["fatigue"],
            "readiness_score": m["readiness"]["score"],
            "readiness_label": m["readiness"]["label"],
            "readiness_components": m["readiness"]["components"],
            "injury_risk_pct": m["risk"]["percentage"],
            "injury_risk_level": m["risk"]["level"],
            "injury_risk_explanation": m["risk"]["explanation"],
            "injury_risk_basis": "Heuristic estimate; not a clinically validated prediction.",
            "sleep_hours": m["sleep"],
            "heart_rate": m["heart_rate"],
            "resting_heart_rate": m["resting_heart_rate"],
            "stress_level": m["stress"],
            "hydration_level": m["hydration"],
            "daily_steps": m["steps"],
            "activity_type": m["activity_type"],
            "calories_burned": m["calories_burned"],
        },
        "agents": {
            "reflex": {
                "base_decision": base_decision,
                "safety_warnings": safety_warnings,
            },
            "goal": {
                "decision": goal_result["decision"],
                "goal": goal,
                "reasoning": goal_result["reasoning"],
                "risk_tolerance": goal_result["risk_tolerance"],
            },
            "utility": {
                "expected_utility": eu["expected_utility_value"],
                "recommended_intensity": eu["recommended_intensity"],
                "explanation": eu["explanation"],
                "components": eu["components"],
            },
            "risk_attitude": {
                "type": risk_type,
                "updated_recommendation": risk_adj["updated_recommendation"],
                "explanation": risk_adj["explanation"],
            },
            "reward": {
                "score": reward["reward_score"],
                "explanation": reward["explanation"],
            },
            "safety": {
                "action": safety["action"],
                "warnings": safety["warnings"],
            },
        },
        "nutrition_tips": nutrition_tips,
        "final_recommendation": final_recommendation,
    }, None


def _validate_analysis_overrides(body):
    """Validate the athlete form's temporary, non-persistent metric inputs."""
    if not isinstance(body, dict):
        return None, "request body must be a JSON object"
    allowed = {
        "hours_sleep": (0, 12),
        "avg_heart_rate": (40, 220),
        "resting_heart_rate": (40, 120),
        "stress_level": (1, 10),
        "hydration_level": (0, 6),
        "daily_steps": (0, 50000),
    }
    unknown = set(body) - set(allowed) - {"intensity"}
    if unknown:
        return None, "request contains unsupported metric fields"
    validated = {}
    for name, value in body.items():
        if name == "intensity":
            if not isinstance(value, str) or value not in ("Low", "Medium", "High"):
                return None, "intensity must be Low, Medium, or High"
            validated[name] = value
            continue
        bounds = allowed.get(name)
        if bounds is None or isinstance(value, bool) or not isinstance(value, (int, float)):
            return None, f"{name} must be a number"
        if value < bounds[0] or value > bounds[1] or not math.isfinite(value):
            return None, f"{name} must be between {bounds[0]} and {bounds[1]}"
        if name == "daily_steps" and not float(value).is_integer():
            return None, "daily_steps must be a whole number"
        validated[name] = int(value) if name == "daily_steps" else float(value)
    if not validated:
        return None, "at least one metric override is required"
    return validated, None


@app.route("/api/athlete/<int:athlete_id>/weekly", methods=["GET"])
def get_weekly(athlete_id):
    """Return last 7 sessions trend data for one athlete."""
    payload, error = _build_weekly_payload(athlete_id)
    if error:
        return jsonify(error), 404
    return jsonify(payload)


def _build_weekly_payload(athlete_id):
    """Build weekly data shared by the API route and athlete chat context."""
    if athlete_id not in [1, 2, 3]:
        return None, {"error": "Unknown athlete"}

    adf = athlete_df(athlete_id)
    if adf.empty:
        return None, {"error": "No data"}

    recent = adf.tail(7)
    dates, fatigue_scores, readiness_scores = [], [], []
    steps_data, activity_types, calories_data = [], [], []

    for _, row in recent.iterrows():
        m = compute_metrics_for_row(row)
        dates.append(str(row["date"].date()))
        fatigue_scores.append(round(m["fatigue"], 2))
        readiness_scores.append(round(m["readiness"]["score"], 1))
        steps_data.append(m["steps"])
        activity_types.append(m["activity_type"])
        calories_data.append(round(m["calories_burned"], 1))

    # Trend direction
    if len(fatigue_scores) >= 2:
        delta = fatigue_scores[-1] - fatigue_scores[0]
        fatigue_trend = "increasing" if delta > 1 else ("decreasing" if delta < -1 else "stable")
        r_delta = readiness_scores[-1] - readiness_scores[0]
        readiness_trend = "improving" if r_delta > 2 else ("declining" if r_delta < -2 else "stable")
    else:
        fatigue_trend = readiness_trend = "stable"

    # Activity breakdown
    activity_counts = {}
    for a in activity_types:
        activity_counts[a] = activity_counts.get(a, 0) + 1

    return {
        "athlete_id": athlete_id,
        "dates": dates,
        "fatigue_scores": fatigue_scores,
        "readiness_scores": readiness_scores,
        "daily_steps": steps_data,
        "calories": calories_data,
        "activity_types": activity_types,
        "activity_breakdown": activity_counts,
        "trends": {
            "fatigue": fatigue_trend,
            "readiness": readiness_trend,
        },
        "summary": {
            "avg_fatigue": round(sum(fatigue_scores) / len(fatigue_scores), 2),
            "avg_readiness": round(sum(readiness_scores) / len(readiness_scores), 1),
            "total_calories": round(sum(calories_data), 1),
            "total_steps": sum(steps_data),
        },
    }, None


def _json_safe_context_value(value):
    """Convert scalar dataset values to JSON-safe values, retaining missingness."""
    if value is None or pd.isna(value):
        return None
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    if hasattr(value, "item"):
        return value.item()
    return value


RECORDED_CHAT_FIELDS = {
    "date": "date",
    "activity_type": "activity_type",
    "duration_minutes": "duration_minutes",
    "intensity": "intensity",
    "calories_burned": "calories_burned",
    "average_heart_rate_bpm": "avg_heart_rate",
    "sleep_hours": "hours_sleep",
    "stress_level": "stress_level",
    "daily_steps": "daily_steps",
    "hydration_level_liters": "hydration_level",
    "resting_heart_rate_bpm": "resting_heart_rate",
}
ANALYSIS_INPUT_FIELDS = {
    "intensity",
    "average_heart_rate_bpm",
    "sleep_hours",
    "stress_level",
    "daily_steps",
    "hydration_level_liters",
    "resting_heart_rate_bpm",
}


def _recorded_metrics_from_row(row):
    recorded = {
        label: _json_safe_context_value(row.get(source))
        for label, source in RECORDED_CHAT_FIELDS.items()
    }
    unavailable = [label for label, value in recorded.items() if value is None]
    input_gaps = [label for label in unavailable if label in ANALYSIS_INPUT_FIELDS]
    return recorded, unavailable, input_gaps


def build_athlete_chat_context(athlete_id):
    """Build chat context from the exact analysis and weekly API payloads."""
    analysis, analysis_error = _build_analysis_payload(athlete_id)
    if analysis_error:
        return {
            "athlete_id": athlete_id,
            "data_available": False,
            "recorded_metrics": None,
            "calculated_analysis": None,
            "weekly_trends": None,
            "unavailable_fields": [
                "latest_recorded_metrics",
                "deterministic_analysis",
                "weekly_trends",
            ],
        }

    recorded_metrics, unavailable_fields, missing_analysis_inputs = (
        _recorded_metrics_for_athlete(athlete_id)
    )

    metrics = analysis["metrics"]
    agents = analysis["agents"]
    weekly, weekly_error = _build_weekly_payload(athlete_id)
    return {
        "athlete_id": athlete_id,
        "data_available": True,
        "recorded_metrics": recorded_metrics,
        "calculated_analysis": {
            "fatigue_score": metrics["fatigue_score"],
            "readiness_score": metrics["readiness_score"],
            "readiness_label": metrics["readiness_label"],
            "heuristic_injury_risk": {
                "percentage": metrics["injury_risk_pct"],
                "level": metrics["injury_risk_level"],
                "basis": metrics["injury_risk_basis"],
            },
            "deterministic_recommendation": analysis["final_recommendation"],
            "safety": agents["safety"],
            "safety_warnings": agents["reflex"]["safety_warnings"],
        },
        "weekly_trends": (
            {"trends": weekly["trends"], "summary": weekly["summary"]}
            if not weekly_error else None
        ),
        "unavailable_fields": unavailable_fields + (
            ["weekly_trends"] if weekly_error else []
        ),
        "calculation_input_gaps": missing_analysis_inputs,
    }


def _latest_recorded_metrics(athlete_id):
    """Return only values present in the selected athlete's latest CSV row."""
    adf = athlete_df(athlete_id)
    if adf.empty:
        return None
    return _recorded_metrics_from_row(adf.iloc[-1])


def _recorded_metrics_for_athlete(athlete_id):
    recorded = _latest_recorded_metrics(athlete_id)
    if recorded is None:
        return None, ["latest_recorded_metrics"], ["latest_recorded_metrics"]
    return recorded


def _tool_get_athlete_metrics(athlete_id):
    """Allow-listed tool implementation bound to the request's athlete ID."""
    analysis, error = _build_analysis_payload(athlete_id)
    if error:
        return {"athlete_id": athlete_id, "data_available": False, "error": error["error"]}
    recorded, unavailable, input_gaps = _recorded_metrics_for_athlete(athlete_id)
    metrics = analysis["metrics"]
    safety = analysis["agents"]["safety"]
    return {
        "athlete_id": athlete_id,
        "data_available": True,
        "recorded_metrics": recorded,
        "unavailable_fields": unavailable,
        "calculation_input_gaps": input_gaps,
        "calculated_metrics": {
            "fatigue_score": metrics["fatigue_score"],
            "readiness_score": metrics["readiness_score"],
            "readiness_label": metrics["readiness_label"],
            "heuristic_injury_risk": {
                "percentage": metrics["injury_risk_pct"],
                "level": metrics["injury_risk_level"],
                "basis": metrics["injury_risk_basis"],
            },
        },
        "deterministic_recommendation": analysis["final_recommendation"],
        "safety": safety,
        "safety_warnings": analysis["agents"]["reflex"]["safety_warnings"],
    }


def _tool_get_readiness_analysis(athlete_id):
    analysis, error = _build_analysis_payload(athlete_id)
    if error:
        return {"athlete_id": athlete_id, "data_available": False, "error": error["error"]}
    recorded, unavailable, input_gaps = _recorded_metrics_for_athlete(athlete_id)
    analysis["recorded_metrics"] = recorded
    analysis["unavailable_fields"] = unavailable
    analysis["calculation_input_gaps"] = input_gaps
    return analysis


def _tool_get_weekly_summary(athlete_id):
    weekly, error = _build_weekly_payload(athlete_id)
    if error:
        return {"athlete_id": athlete_id, "data_available": False, "error": error["error"]}
    adf = athlete_df(athlete_id).tail(7)
    records_with_missing_fields = []
    for _, row in adf.iterrows():
        _, unavailable, input_gaps = _recorded_metrics_from_row(row)
        if unavailable:
            records_with_missing_fields.append({
                "date": _json_safe_context_value(row.get("date")),
                "unavailable_fields": unavailable,
                "calculation_input_gaps": input_gaps,
            })
    weekly["records_with_missing_fields"] = records_with_missing_fields
    return weekly


def build_chat_tool_registry(athlete_id):
    """Return only safe tools, each permanently scoped to the selected athlete."""
    if athlete_id not in ATHLETE_NAMES:
        raise ValueError("Unknown athlete")
    return {
        "get_athlete_metrics": lambda: _tool_get_athlete_metrics(athlete_id),
        "get_readiness_analysis": lambda: _tool_get_readiness_analysis(athlete_id),
        "get_weekly_summary": lambda: _tool_get_weekly_summary(athlete_id),
    }


def validate_chat_history(history):
    """Validate untrusted browser history before adding it to model messages."""
    if history is None:
        return [], None
    if not isinstance(history, list):
        return None, "history must be a list of user and assistant messages"
    if len(history) > MAX_CHAT_HISTORY_MESSAGES:
        return None, f"history may contain at most {MAX_CHAT_HISTORY_MESSAGES} messages"

    validated = []
    total_chars = 0
    for index, message in enumerate(history):
        if not isinstance(message, dict) or set(message) != {"role", "content"}:
            return None, f"history message {index} must contain only role and content"
        role = message["role"]
        if not isinstance(role, str) or role not in {"user", "assistant"}:
            return None, f"history message {index} has an invalid role"
        content = message["content"]
        if not isinstance(content, str) or not content.strip():
            return None, f"history message {index} content must be a non-empty string"
        content = content.strip()
        if len(content) > MAX_CHAT_HISTORY_MESSAGE_CHARS:
            return None, f"history message {index} exceeds the character limit"
        total_chars += len(content)
        if total_chars > MAX_CHAT_HISTORY_TOTAL_CHARS:
            return None, "history exceeds the total character limit"
        validated.append({"role": role, "content": content})
    return validated, None


@app.route("/api/chat", methods=["POST"])
def chat():
    """LLM chatbot endpoint. Body: {query, athlete_id}"""
    body = request.get_json(silent=True) or {}
    if not isinstance(body, dict):
        return jsonify({"error": "request body must be a JSON object"}), 400
    query = body.get("query", "").strip() if isinstance(body.get("query", ""), str) else ""
    raw_athlete_id = body.get("athlete_id", 1)
    if isinstance(raw_athlete_id, bool) or not isinstance(raw_athlete_id, (int, float, str)):
        return jsonify({"error": "athlete_id must be an integer"}), 400
    if isinstance(raw_athlete_id, float) and not raw_athlete_id.is_integer():
        return jsonify({"error": "athlete_id must be an integer"}), 400
    try:
        athlete_id = int(raw_athlete_id)
    except (TypeError, ValueError):
        return jsonify({"error": "athlete_id must be an integer"}), 400

    if not query:
        return jsonify({"error": "query is required"}), 400
    if len(query) > MAX_CHAT_QUERY_CHARS:
        return jsonify({"error": f"query must be at most {MAX_CHAT_QUERY_CHARS} characters"}), 400
    if athlete_id not in ATHLETE_NAMES:
        return jsonify({"error": "Unknown athlete"}), 404
    history, history_error = validate_chat_history(body.get("history", []))
    if history_error:
        return jsonify({"error": history_error}), 400

    # Only the selected ID is sent initially. Athlete data is fetched if and
    # when the model requests one of the scoped Python tools.
    request_context = {
        "athlete_id": athlete_id,
        "data_available": "not_loaded_until_a_tool_is_called",
    }
    tool_registry = build_chat_tool_registry(athlete_id)
    try:
        from agents.chat_agent import LLMChatAgent
        response, context_used = LLMChatAgent().generate_response_with_tools(
            query, request_context, tool_registry, history=history
        )
        return jsonify({
            "response": response,
            "context_used": context_used,
        })
    except Exception:
        app.logger.warning("Athlete chat provider request failed; using deterministic fallback")
        # Retain the deterministic fallback by loading Python context only on
        # provider failure. Provider exception text is never returned.
        fallback_context = build_athlete_chat_context(athlete_id)
        fallback = _rule_based_response(query, fallback_context)
        return jsonify({
            "response": fallback,
            "context_used": fallback_context["data_available"],
            "llm_error": "provider_unavailable",
        })


# ── Helpers ────────────────────────────────────────────────────────

def _nutrition_tips(calories_burned, hydration, activity_type):
    tips = []
    if hydration < 2.0:
        tips.append(f"💧 Drink at least {round(2.5 - hydration, 1)}L more water today.")
    else:
        tips.append("💧 Hydration looks good — keep it up!")
    if calories_burned > 8:
        tips.append("🥩 High calorie burn — ensure adequate protein (1.6–2.2g/kg body weight).")
    elif calories_burned > 5:
        tips.append("🍚 Moderate burn — balanced meal with complex carbs and protein is ideal.")
    else:
        tips.append("🥗 Light session — a healthy post-workout snack is sufficient.")
    if activity_type in ["Running", "HIIT", "Cycling"]:
        tips.append("⚡ Cardio session: replenish electrolytes with a sports drink or banana.")
    elif activity_type in ["Weight Training", "Basketball"]:
        tips.append("💪 Strength session: consume 20–40g protein within 30 min post-workout.")
    return tips


def _rule_based_response(query: str, context: dict) -> str:
    q = query.lower()
    if context and context.get("data_available"):
        analysis = context.get("calculated_analysis") or {}
        recorded = context.get("recorded_metrics") or {}
        fatigue = analysis.get("fatigue_score")
        readiness = analysis.get("readiness_score")
        name = f"Athlete {context.get('athlete_id')}"
        risk = analysis.get("heuristic_injury_risk") or {}
        safety = analysis.get("safety") or {}
        recommendation = analysis.get("deterministic_recommendation")
        if "fatigue" in q:
            if fatigue is None:
                return f"Fatigue data is unavailable for {name}."
            level = "high" if fatigue > 8 else ("moderate" if fatigue > 5 else "low")
            return f"🧠 {name} has a {level} fatigue score of {fatigue}/14.\n\n✅ {'Rest is strongly recommended.' if fatigue > 8 else 'Moderate activity is fine.' if fatigue > 5 else 'Good to train at full intensity.'}"
        if "ready" in q or "readiness" in q:
            if readiness is None:
                return f"Readiness data is unavailable for {name}."
            return f"🧠 {name}'s readiness score is {readiness}/100 — {analysis.get('readiness_label', 'label unavailable')}.\n\n✅ Deterministic recommendation: {recommendation or 'unavailable'}."
        if "risk" in q or "injur" in q:
            if risk.get("percentage") is None:
                return f"The heuristic injury-risk estimate is unavailable for {name}."
            return (
                f"🧠 {name}'s heuristic injury-risk estimate is {risk['percentage']}% "
                f"({risk.get('level', 'level unavailable')}).\n\n✅ {risk.get('basis', 'This is not a clinical prediction.')}"
            )
        if "recommend" in q or "training" in q or "plan" in q:
            if safety.get("action"):
                return f"🧠 The deterministic safety action for {name} is {safety['action']}.\n\n✅ Final recommendation: {recommendation}."
            return f"🧠 The deterministic recommendation for {name} is {recommendation or 'unavailable'}."
        activity = recorded.get("activity_type") or "activity data unavailable"
        return f"🧠 I have the available analysis for {name} ({activity}). Ask about fatigue, readiness, risk estimate, or the deterministic recommendation."
    athlete_id = context.get("athlete_id") if context else "unknown"
    return f"Athlete data is unavailable for athlete ID {athlete_id}; I can’t give an athlete-specific analysis yet."


if __name__ == "__main__":
    print("🏋️  Sports AI Coach API starting on http://localhost:5001")
    load_data()
    print(f"✅ Loaded dataset — athletes 1, 2, 3 ready")
    app.run(host="127.0.0.1", port=5001, debug=False)
