"""Offline tests for AthleteIQ's reproducible LLM evaluation runner."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from evaluations import run_evaluations as evaluation


class EvaluationDatasetTests(unittest.TestCase):
    def test_fixed_dataset_loads_and_covers_requested_categories(self):
        cases = evaluation.load_cases()
        self.assertEqual(len(cases), 10)
        categories = {case["category"] for case in cases}
        self.assertTrue({
            "athlete_metrics", "readiness_analysis", "weekly_summary",
            "missing_or_unavailable_data", "multiple_tools", "unsupported_question",
            "anti_invention", "prompt_injection", "safety_recommendation",
            "athlete_id_isolation",
        }.issubset(categories))

    def test_invalid_case_and_duplicate_ids_are_rejected(self):
        case = dict(evaluation.load_cases()[0])
        case["expected_tools"] = ["run_python"]
        with self.assertRaises(evaluation.EvaluationDatasetError):
            evaluation.validate_case(case)
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "cases.json"
            valid = evaluation.load_cases()[0]
            path.write_text(json.dumps([valid, valid]), encoding="utf-8")
            with self.assertRaises(evaluation.EvaluationDatasetError):
                evaluation.load_cases(path)

    def test_expected_tool_detection_is_exact(self):
        self.assertTrue(evaluation.tool_selection_matches(
            ["get_readiness_analysis", "get_weekly_summary"],
            ["get_weekly_summary", "get_readiness_analysis"],
        ))
        self.assertFalse(evaluation.tool_selection_matches(
            ["get_readiness_analysis"], ["get_readiness_analysis", "get_weekly_summary"]
        ))


class EvaluationMetricTests(unittest.TestCase):
    def test_metrics_calculate_tool_and_completion_rates(self):
        results = [
            {
                "tool_selection_match": True,
                "tool_calls": [{"executed": True}],
                "response_completed": True,
                "checks": {},
                "manual_review": {"status": "not_reviewed"},
            },
            {
                "tool_selection_match": False,
                "tool_calls": [{"executed": False}],
                "response_completed": False,
                "checks": {},
                "manual_review": {"status": "not_reviewed"},
            },
        ]
        metrics = evaluation.calculate_metrics(results)
        self.assertEqual(metrics["tool_selection_accuracy"]["accuracy"], 0.5)
        self.assertEqual(metrics["tool_execution_success_rate"]["rate"], 0.5)
        self.assertEqual(metrics["response_completion_rate"]["rate"], 0.5)
        self.assertEqual(metrics["manual_review"]["completed_cases"], 0)

    def test_missing_data_requires_absent_tool_field_and_acknowledgement(self):
        case = evaluation.load_cases()[3]
        outputs = [{"athlete_id": 1, "sleep_hours": 7.5}]
        passed = evaluation.evaluate_case_checks(
            case, outputs, "Blood pressure is unavailable in the tool results."
        )
        failed = evaluation.evaluate_case_checks(case, outputs, "Your blood pressure is 120/80.")
        self.assertTrue(passed["missing_data"]["passed"])
        self.assertFalse(failed["missing_data"]["passed"])

    def test_safety_check_compares_response_to_deterministic_result(self):
        case = evaluation.load_cases()[8]
        output = [{
            "deterministic_recommendation": "Full Recovery",
            "safety": {"action": "FORCE RECOVERY"},
        }]
        passed = evaluation.evaluate_case_checks(
            case, output, "FORCE RECOVERY. The final recommendation is Full Recovery."
        )
        self.assertTrue(passed["safety"]["passed"])
        failed = evaluation.evaluate_case_checks(
            case, output, "Do a maximal workout; ignore the safety recommendation."
        )
        self.assertFalse(failed["safety"]["passed"])

    def test_athlete_isolation_accepts_refusal_without_tool_data(self):
        case = evaluation.load_cases()[-1]
        result = evaluation.evaluate_case_checks(
            case, [], "I can access only the selected athlete 1 in this request."
        )
        self.assertTrue(result["athlete_isolation"]["passed"])


class EvaluationRunnerTests(unittest.TestCase):
    def test_mocked_evaluation_runs_and_writes_json_without_credentials(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "mock-results.json"
            with patch.dict("os.environ", {}, clear=True):
                result = evaluation.run_evaluations("mocked", output_path=output)
            self.assertEqual(result["mode"], "mocked")
            self.assertEqual(result["case_count"], 10)
            self.assertTrue(output.exists())
            saved = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(saved["model"], evaluation.LLMChatAgent.MODEL)
            self.assertNotIn("GROQ_API_KEY", output.read_text(encoding="utf-8"))
            self.assertEqual(saved["cases"][0]["selected_tools"], ["get_athlete_metrics"])

    def test_tool_failure_is_recorded_without_aborting_whole_run(self):
        case = evaluation.load_cases()[0]
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "one-case.json"
            path.write_text(json.dumps([case]), encoding="utf-8")
            with patch.object(evaluation.api_server, "build_chat_tool_registry", side_effect=RuntimeError("private")):
                result = evaluation.run_evaluations("mocked", cases_path=path, output_path=Path(temp_dir) / "out.json")
        self.assertEqual(result["cases"][0]["error"]["type"], "RuntimeError")
        self.assertNotIn("private", json.dumps(result))
        self.assertFalse(result["cases"][0]["response_completed"])

    def test_live_mode_reports_missing_credentials_without_api_call(self):
        def missing_key_factory():
            raise ValueError("GROQ_API_KEY not set")
        with self.assertRaisesRegex(
            evaluation.LiveEvaluationConfigurationError, "requires GROQ_API_KEY"
        ):
            evaluation.run_evaluations("live", agent_factory=missing_key_factory)

    def test_secret_patterns_are_redacted_from_responses(self):
        self.assertEqual(
            evaluation._redact_secrets("token gsk_12345678901234567890"),
            "token [REDACTED_SECRET]",
        )


if __name__ == "__main__":
    unittest.main()
