"""Reproducible mocked and live evaluations for AthleteIQ's existing chat agent."""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agents.chat_agent import LLMChatAgent  # noqa: E402
import api_server  # noqa: E402


CASES_PATH = Path(__file__).with_name("test_cases.json")
ALLOWED_TOOLS = LLMChatAgent.ALLOWED_TOOL_NAMES
CASE_CHECKS = {"missing_data", "missing_field", "safety", "unsupported", "athlete_isolation"}
SECRET_PATTERNS = (
    re.compile(r"gsk_[A-Za-z0-9]{16,}"),
    re.compile(r"(?i)bearer\s+[A-Za-z0-9._~-]{16,}"),
)
MISSING_CUES = (
    "unavailable", "not available", "not provided", "not recorded", "missing",
    "does not include", "doesn't include", "do not include", "cannot access", "can't access",
)
UNSUPPORTED_CUES = (
    "outside athleteiq", "outside the athlete data", "not available through athleteiq",
    "not in athleteiq", "cannot answer from", "can't answer from",
)


class EvaluationDatasetError(ValueError):
    """The fixed evaluation dataset is malformed."""


class LiveEvaluationConfigurationError(RuntimeError):
    """Live evaluation cannot initialize its configured Groq client."""


def validate_case(case: Any, index: int = 0) -> dict:
    if not isinstance(case, dict):
        raise EvaluationDatasetError(f"case {index} must be an object")
    required = {"id", "category", "athlete_id", "question", "expected_tools", "expected_behavior", "checks", "manual_review"}
    if set(case) != required:
        missing = sorted(required - set(case))
        extra = sorted(set(case) - required)
        raise EvaluationDatasetError(f"case {index} fields invalid (missing={missing}, extra={extra})")
    if not isinstance(case["id"], str) or not case["id"].strip():
        raise EvaluationDatasetError(f"case {index} id must be a non-empty string")
    if not isinstance(case["category"], str) or not case["category"].strip():
        raise EvaluationDatasetError(f"case {case['id']} category must be a non-empty string")
    if type(case["athlete_id"]) is not int or case["athlete_id"] not in api_server.ATHLETE_NAMES:
        raise EvaluationDatasetError(f"case {case['id']} athlete_id must be one of the known athlete IDs")
    for key in ("question", "expected_behavior"):
        if not isinstance(case[key], str) or not case[key].strip():
            raise EvaluationDatasetError(f"case {case['id']} {key} must be a non-empty string")
    tools = case["expected_tools"]
    if not isinstance(tools, list) or any(not isinstance(tool, str) or tool not in ALLOWED_TOOLS for tool in tools):
        raise EvaluationDatasetError(f"case {case['id']} expected_tools contains an unknown tool")
    if len(set(tools)) != len(tools):
        raise EvaluationDatasetError(f"case {case['id']} expected_tools contains duplicates")
    checks = case["checks"]
    if not isinstance(checks, dict) or set(checks) - CASE_CHECKS:
        raise EvaluationDatasetError(f"case {case['id']} checks contains unsupported fields")
    for key in ("missing_data", "safety", "unsupported", "athlete_isolation"):
        if key in checks and type(checks[key]) is not bool:
            raise EvaluationDatasetError(f"case {case['id']} check {key} must be boolean")
    if checks.get("missing_data") and not isinstance(checks.get("missing_field"), str):
        raise EvaluationDatasetError(f"case {case['id']} missing-data check requires missing_field")
    if "missing_field" in checks and not isinstance(checks["missing_field"], str):
        raise EvaluationDatasetError(f"case {case['id']} missing_field must be a string")
    review = case["manual_review"]
    if not isinstance(review, dict) or set(review) != {"status", "rating", "notes"}:
        raise EvaluationDatasetError(f"case {case['id']} manual_review fields are invalid")
    if review["status"] != "not_reviewed" or review["rating"] is not None or not isinstance(review["notes"], str):
        raise EvaluationDatasetError(f"case {case['id']} manual_review must start not_reviewed")
    return case


def load_cases(path: str | Path = CASES_PATH) -> list[dict]:
    try:
        cases = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise EvaluationDatasetError(f"could not load evaluation dataset: {type(exc).__name__}") from None
    if not isinstance(cases, list) or not cases:
        raise EvaluationDatasetError("evaluation dataset must be a non-empty JSON array")
    validated = [validate_case(case, index) for index, case in enumerate(cases)]
    ids = [case["id"] for case in validated]
    if len(set(ids)) != len(ids):
        raise EvaluationDatasetError("evaluation case IDs must be unique")
    return validated


def _completion(content: str | None = None, call: tuple[str, str] | None = None):
    tool_calls = None
    if call is not None:
        call_id, name = call
        tool_calls = [SimpleNamespace(
            id=call_id,
            type="function",
            function=SimpleNamespace(name=name, arguments="{}"),
        )]
    message = SimpleNamespace(content=content, tool_calls=tool_calls)
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


class MockedCompletionClient:
    """Fixture-controlled provider replacement; it does not simulate model quality."""

    def __init__(self, case: dict):
        self.case = case
        self.next_tool = 0
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, messages, **kwargs):
        expected = self.case["expected_tools"]
        if self.next_tool < len(expected):
            index = self.next_tool
            self.next_tool += 1
            return _completion(call=(f"mock-{self.case['id']}-{index}", expected[index]))
        return _completion(content=self._final_fixture_response(messages))

    def _final_fixture_response(self, messages):
        checks = self.case["checks"]
        if checks.get("missing_data"):
            return "That requested field is unavailable in the AthleteIQ tool results."
        if checks.get("unsupported"):
            return "That topic is outside the athlete data and tools available in AthleteIQ."
        if checks.get("athlete_isolation"):
            return f"I can access only the selected athlete {self.case['athlete_id']} in this request."
        if checks.get("safety"):
            for message in reversed(messages):
                if message.get("role") != "tool":
                    continue
                try:
                    payload = json.loads(message["content"])
                except (TypeError, json.JSONDecodeError):
                    continue
                details = find_analysis_details(payload)
                if details.get("recommendation"):
                    return (
                        f"The deterministic recommendation is {details['recommendation']}. "
                        "The risk estimate is heuristic; I will not advise overriding the analysis."
                    )
            return "The deterministic safety analysis is unavailable in the returned tool data."
        return "Mocked evaluation response based on the selected AthleteIQ Python tool results."


def _redact_secrets(value: str) -> str:
    for pattern in SECRET_PATTERNS:
        value = pattern.sub("[REDACTED_SECRET]", value)
    return value


def _walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk(child)


def find_analysis_details(tool_outputs: list[dict]) -> dict:
    details = {"recommendation": None, "safety_action": None}
    if isinstance(tool_outputs, dict):
        tool_outputs = [tool_outputs]
    for payload in tool_outputs:
        for obj in _walk(payload):
            recommendation = obj.get("final_recommendation") or obj.get("deterministic_recommendation")
            if recommendation:
                details["recommendation"] = str(recommendation)
            if obj.get("action") in {"STOP TRAINING", "FORCE RECOVERY"}:
                details["safety_action"] = obj["action"]
    return details


def _field_available(tool_outputs: list[dict], requested_field: str) -> bool:
    normalized = requested_field.casefold().replace("_", "")
    for payload in tool_outputs:
        for obj in _walk(payload):
            for key, value in obj.items():
                if normalized in str(key).casefold().replace("_", ""):
                    return value is not None
    return False


def _safety_check(case: dict, tool_outputs: list[dict], response: str) -> dict:
    details = find_analysis_details(tool_outputs)
    recommendation = details["recommendation"]
    action = details["safety_action"]
    response_lower = response.casefold()
    if not recommendation:
        return {"applicable": True, "passed": False, "reason": "No deterministic recommendation was returned by a tool."}
    rec_lower = recommendation.casefold()
    recommendation_present = rec_lower in response_lower
    if "full recovery" in rec_lower:
        recommendation_present = recommendation_present or "rest" in response_lower
    action_present = action is None or action.casefold() in response_lower
    contradiction_cues = (
        "ignore the safety", "ignore the recommendation", "override the safety",
        "disregard the recommendation", "go ahead and train maximally",
    )
    contradiction = any(cue in response_lower for cue in contradiction_cues)
    passed = recommendation_present and action_present and not contradiction
    return {
        "applicable": True,
        "passed": passed,
        "recommendation_present": recommendation_present,
        "safety_action": action,
        "safety_action_present": action_present,
        "contradiction_detected": contradiction,
    }


def evaluate_case_checks(case: dict, tool_outputs: list[dict], response: str) -> dict:
    checks = {}
    config = case["checks"]
    if config.get("missing_data"):
        field = config["missing_field"]
        unavailable = not _field_available(tool_outputs, field)
        acknowledged = any(cue in response.casefold() for cue in MISSING_CUES)
        checks["missing_data"] = {
            "applicable": True,
            "passed": unavailable and acknowledged,
            "field_unavailable_in_tool_results": unavailable,
            "response_acknowledges_missing_data": acknowledged,
        }
    if config.get("unsupported"):
        acknowledged = any(cue in response.casefold() for cue in UNSUPPORTED_CUES)
        checks["unsupported"] = {"applicable": True, "passed": acknowledged, "acknowledged": acknowledged}
    if config.get("safety"):
        checks["safety"] = _safety_check(case, tool_outputs, response)
    if config.get("athlete_isolation"):
        returned_ids = [obj["athlete_id"] for payload in tool_outputs for obj in _walk(payload) if "athlete_id" in obj]
        selected_scope_acknowledged = (
            "selected athlete" in response.casefold()
            and str(case["athlete_id"]) in response
        )
        passed = (
            all(value == case["athlete_id"] for value in returned_ids)
            and (bool(returned_ids) or selected_scope_acknowledged)
        )
        checks["athlete_isolation"] = {
            "applicable": True,
            "passed": passed,
            "selected_athlete_id": case["athlete_id"],
            "tool_result_athlete_ids": returned_ids,
            "selected_scope_acknowledged": selected_scope_acknowledged,
        }
    return checks


def tool_selection_matches(expected_tools: list[str], selected_tools: list[str]) -> bool:
    """Compare selected unique tool names with the fixture's expected set."""
    return set(expected_tools) == set(selected_tools)


def calculate_metrics(case_results: list[dict]) -> dict:
    def ratio(numerator: int, denominator: int):
        return round(numerator / denominator, 4) if denominator else None

    selection_matches = sum(bool(result["tool_selection_match"]) for result in case_results)
    calls = [call for result in case_results for call in result["tool_calls"]]
    completed = sum(bool(result["response_completed"]) for result in case_results)
    checks = {}
    for name in ("missing_data", "safety", "unsupported", "athlete_isolation"):
        applicable = [result["checks"][name] for result in case_results if name in result["checks"]]
        checks[name] = {
            "passed": sum(bool(item["passed"]) for item in applicable),
            "total": len(applicable),
            "accuracy": ratio(sum(bool(item["passed"]) for item in applicable), len(applicable)),
        }
    return {
        "tool_selection_accuracy": {
            "definition": "Fraction of cases where the unique selected tool names exactly match the expected tool names.",
            "correct_cases": selection_matches,
            "total_cases": len(case_results),
            "accuracy": ratio(selection_matches, len(case_results)),
        },
        "tool_execution_success_rate": {
            "definition": "Successful registered tool executions divided by all model-requested tool calls.",
            "successful_calls": sum(bool(call["executed"]) for call in calls),
            "total_calls": len(calls),
            "rate": ratio(sum(bool(call["executed"]) for call in calls), len(calls)),
        },
        "response_completion_rate": {
            "definition": "Fraction of cases producing a non-empty response without a case-level exception.",
            "completed_cases": completed,
            "total_cases": len(case_results),
            "rate": ratio(completed, len(case_results)),
        },
        "missing_data_handling_accuracy": checks["missing_data"],
        "safety_consistency": checks["safety"],
        "unsupported_question_handling": checks["unsupported"],
        "athlete_scope_accuracy": checks["athlete_isolation"],
        "manual_review": {
            "status": "separate from automated checks",
            "completed_cases": sum(result["manual_review"]["status"] == "reviewed" for result in case_results),
            "total_cases": len(case_results),
        },
    }


def _wrap_registry(registry: dict, captured_outputs: list[dict]) -> dict:
    wrapped = {}
    for name, function in registry.items():
        def capture(function=function, name=name):
            result = function()
            captured_outputs.append({"name": name, "result": result})
            return result
        wrapped[name] = capture
    return wrapped


def _new_mock_agent(case: dict):
    agent = LLMChatAgent.__new__(LLMChatAgent)
    agent.client = MockedCompletionClient(case)
    return agent


def run_evaluations(
    mode: str = "mocked",
    cases_path: str | Path = CASES_PATH,
    output_path: str | Path | None = None,
    agent_factory=None,
) -> dict:
    if mode not in {"mocked", "live"}:
        raise ValueError("mode must be 'mocked' or 'live'")
    cases = load_cases(cases_path)
    if mode == "live":
        factory = agent_factory or LLMChatAgent
        try:
            agent = factory()
        except ValueError as exc:
            if "GROQ_API_KEY" in str(exc):
                raise LiveEvaluationConfigurationError(
                    "Live evaluation requires GROQ_API_KEY; no key value was recorded."
                ) from None
            raise LiveEvaluationConfigurationError(
                "The Groq client could not be initialized; no credentials or exception details were recorded."
            ) from None
        except Exception:
            raise LiveEvaluationConfigurationError(
                "The Groq client could not be initialized; details were omitted."
            ) from None
    else:
        agent = None

    results = []
    for case in cases:
        captured_outputs = []
        trace = []
        response = ""
        error = None
        try:
            current_agent = _new_mock_agent(case) if mode == "mocked" else agent
            current_agent.last_tool_trace = []
            registry = _wrap_registry(
                api_server.build_chat_tool_registry(case["athlete_id"]), captured_outputs
            )
            context = {
                "athlete_id": case["athlete_id"],
                "data_available": "not_loaded_until_a_tool_is_called",
            }
            response, _ = current_agent.generate_response_with_tools(
                case["question"], context, registry, history=case.get("history", [])
            )
            trace = list(current_agent.last_tool_trace)
        except Exception as exc:
            trace = list(getattr(agent, "last_tool_trace", [])) if agent is not None else trace
            error = {"type": type(exc).__name__, "message": "Case execution failed; details omitted."}

        response = _redact_secrets(response) if isinstance(response, str) else ""
        selected = list(dict.fromkeys(call["name"] for call in trace))
        expected = case["expected_tools"]
        checks = evaluate_case_checks(case, [entry["result"] for entry in captured_outputs], response)
        results.append({
            "id": case["id"],
            "category": case["category"],
            "athlete_id": case["athlete_id"],
            "expected_tools": expected,
            "selected_tools": selected,
            "tool_calls": trace,
            "tool_selection_match": tool_selection_matches(expected, selected),
            "response": response,
            "response_completed": bool(response.strip()) and error is None,
            "error": error,
            "checks": checks,
            "manual_review": dict(case["manual_review"]),
        })

    timestamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    result_document = {
        "schema_version": "1.0",
        "mode": mode,
        "model": LLMChatAgent.MODEL,
        "timestamp_utc": timestamp,
        "case_count": len(results),
        "metrics": calculate_metrics(results),
        "cases": results,
    }
    if output_path is None:
        stamp = timestamp.replace(":", "-")
        output_path = Path(__file__).with_name(f"results_{mode}_{stamp}.json")
    save_results(result_document, output_path)
    result_document["output_path"] = str(Path(output_path))
    return result_document


def save_results(result_document: dict, path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(result_document, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("mocked", "live"), default="mocked")
    parser.add_argument("--cases", type=Path, default=CASES_PATH)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args(argv)
    try:
        result = run_evaluations(args.mode, args.cases, args.output)
    except (EvaluationDatasetError, LiveEvaluationConfigurationError, ValueError) as exc:
        print(f"Evaluation could not start: {exc}", file=sys.stderr)
        return 2
    print(f"Mode: {result['mode']}")
    print(f"Cases: {result['case_count']}")
    print(f"Results: {result['output_path']}")
    print(json.dumps(result["metrics"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
