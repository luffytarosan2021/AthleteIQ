"""Regression tests for the deterministic Flask athlete analysis route."""

import unittest
from unittest.mock import patch

import pandas as pd

import api_server


class AnalysisRouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        api_server.app.config.update(TESTING=True)
        cls.client = api_server.app.test_client()

    @staticmethod
    def athlete_rows():
        return pd.DataFrame([{"date": pd.Timestamp("2024-01-03")}])

    @staticmethod
    def metrics(
        *, fatigue=3.0, readiness=80.0, risk_probability=0.2,
        heart_rate=100.0, sleep=8.0
    ):
        return {
            "fatigue": fatigue,
            "readiness": {
                "score": readiness,
                "label": "Good",
                "components": {},
            },
            "risk": {
                "probability": risk_probability,
                "percentage": round(risk_probability * 100, 1),
                "level": "Low",
                "explanation": [],
            },
            "sleep": sleep,
            "heart_rate": heart_rate,
            "resting_heart_rate": 65.0,
            "stress": 3.0,
            "hydration": 2.5,
            "steps": 8000,
            "training_load": 6,
            "intensity": "Medium",
            "activity_type": "Running",
            "calories_burned": 5.0,
        }

    def get_analysis(self, metrics, goal_result=None):
        if goal_result is None:
            goal_result = {
                "decision": "High Intensity Training",
                "reasoning": "Test goal result",
                "risk_tolerance": 0.3,
            }
        with (
            patch.object(api_server, "athlete_df", return_value=self.athlete_rows()),
            patch.object(api_server, "compute_metrics_for_row", return_value=metrics),
            patch.object(api_server.GoalAgent, "adjust", return_value=goal_result),
        ):
            return self.client.get("/api/athlete/1/analysis")

    def test_normal_readiness_keeps_frontend_response_shape(self):
        response = self.get_analysis(self.metrics())

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["metrics"]["readiness_score"], 80.0)
        self.assertEqual(data["final_recommendation"], "High Intensity Training")
        self.assertIn("injury_risk_pct", data["metrics"])
        self.assertIn("injury_risk_basis", data["metrics"])
        self.assertIn("reflex", data["agents"])
        self.assertIn("goal", data["agents"])
        self.assertIn("utility", data["agents"])
        self.assertIn("risk_attitude", data["agents"])
        self.assertIn("safety", data["agents"])
        self.assertIn("nutrition_tips", data)

    def test_expected_utility_is_calculated_and_passed_to_goal_agent(self):
        readiness = 80.0
        injury_risk = 0.2
        expected_utility = api_server.calculate_expected_utility(readiness, injury_risk)
        self.assertEqual(expected_utility["expected_utility_value"], 44.0)
        self.assertEqual(expected_utility["recommended_intensity"], "Moderate")

        goal_result = {
            "decision": "Moderate Training",
            "reasoning": "Test goal result",
            "risk_tolerance": 0.4,
        }
        metrics = self.metrics(readiness=readiness, risk_probability=injury_risk)
        with (
            patch.object(api_server, "athlete_df", return_value=self.athlete_rows()),
            patch.object(api_server, "compute_metrics_for_row", return_value=metrics),
            patch.object(api_server.GoalAgent, "adjust", return_value=goal_result) as adjust,
        ):
            response = self.client.get("/api/athlete/1/analysis")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(adjust.call_args.kwargs["expected_utility"], 44.0)
        self.assertNotEqual(adjust.call_args.kwargs["expected_utility"], readiness)
        self.assertEqual(
            response.get_json()["agents"]["utility"]["expected_utility"], 44.0
        )

    def test_high_fatigue_hard_safety_rule_overrides_goal_decision(self):
        response = self.get_analysis(self.metrics(fatigue=13.0))

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["agents"]["safety"]["action"], "FORCE RECOVERY")
        self.assertEqual(data["final_recommendation"], "Full Recovery")

    def test_high_heart_rate_hard_safety_rule_overrides_goal_decision(self):
        response = self.get_analysis(self.metrics(heart_rate=181.0))

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["agents"]["safety"]["action"], "STOP TRAINING")
        self.assertEqual(data["final_recommendation"], "Full Recovery")

    def test_missing_athlete_data_returns_existing_404_contract(self):
        with patch.object(api_server, "athlete_df", return_value=pd.DataFrame()):
            response = self.client.get("/api/athlete/1/analysis")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.get_json(), {"error": "No data"})

    def test_metric_calculation_uses_defaults_for_missing_row_fields(self):
        metrics = api_server.compute_metrics_for_row({})

        self.assertEqual(metrics["sleep"], 7.0)
        self.assertEqual(metrics["heart_rate"], 100.0)
        self.assertGreaterEqual(metrics["readiness"]["score"], 0)
        self.assertGreaterEqual(metrics["risk"]["probability"], 0.02)

    def test_post_analysis_recalculates_from_valid_unsaved_form_overrides(self):
        captured = {}

        def capture_row(row):
            captured.update(row.to_dict())
            return self.metrics()

        with (
            patch.object(api_server, "athlete_df", return_value=self.athlete_rows()),
            patch.object(api_server, "compute_metrics_for_row", side_effect=capture_row),
        ):
            response = self.client.post(
                "/api/athlete/1/analysis",
                json={
                    "hours_sleep": 6.5,
                    "avg_heart_rate": 110,
                    "resting_heart_rate": 65,
                    "stress_level": 4,
                    "hydration_level": 2.2,
                    "daily_steps": 9000,
                    "intensity": "High",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(captured["hours_sleep"], 6.5)
        self.assertEqual(captured["avg_heart_rate"], 110)
        self.assertEqual(captured["intensity"], "High")
        self.assertEqual(response.get_json()["athlete_id"], 1)

    def test_post_analysis_rejects_invalid_override_values(self):
        response = self.client.post(
            "/api/athlete/1/analysis", json={"hours_sleep": 99}
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("hours_sleep", response.get_json()["error"])

    def test_post_analysis_rejects_unknown_override_fields(self):
        response = self.client.post(
            "/api/athlete/1/analysis", json={"athlete_id": 2}
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("unsupported", response.get_json()["error"])


if __name__ == "__main__":
    unittest.main()
