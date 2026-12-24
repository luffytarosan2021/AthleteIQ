"""Tests for structured chat context and the Flask chat contract."""

import unittest
from unittest.mock import patch

import pandas as pd

import api_server


def analysis_payload(athlete_id=2):
    return {
        "athlete_id": athlete_id,
        "metrics": {
            "fatigue_score": 5.5,
            "readiness_score": 68.0,
            "readiness_label": "Good",
            "injury_risk_pct": 22.0,
            "injury_risk_level": "Low",
            "injury_risk_basis": "Heuristic estimate; not a clinically validated prediction.",
        },
        "agents": {
            "safety": {"action": None, "warnings": []},
            "reflex": {"safety_warnings": ["Example warning"]},
        },
        "final_recommendation": "Moderate Training",
    }


class ChatContextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        api_server.app.config.update(TESTING=True)
        cls.client = api_server.app.test_client()

    def test_context_uses_selected_athlete_analysis_and_weekly_data(self):
        rows = pd.DataFrame([{
            "date": pd.Timestamp("2024-02-01"),
            "activity_type": "Swimming",
            "duration_minutes": 40,
            "intensity": "Medium",
            "calories_burned": 4.5,
            "avg_heart_rate": 120,
            "hours_sleep": 7.5,
            "stress_level": 4,
            "daily_steps": 7000,
            "hydration_level": 2.1,
            "resting_heart_rate": 64,
        }])
        weekly = {
            "trends": {"fatigue": "stable", "readiness": "improving"},
            "summary": {"avg_fatigue": 5.1, "avg_readiness": 69.0},
        }
        with (
            patch.object(api_server, "_build_analysis_payload", return_value=(analysis_payload(2), None)) as analysis,
            patch.object(api_server, "_build_weekly_payload", return_value=(weekly, None)),
            patch.object(api_server, "athlete_df", return_value=rows) as athlete_data,
        ):
            context = api_server.build_athlete_chat_context(2)

        analysis.assert_called_once_with(2)
        athlete_data.assert_called_once_with(2)
        self.assertEqual(context["athlete_id"], 2)
        self.assertEqual(context["recorded_metrics"]["activity_type"], "Swimming")
        self.assertEqual(context["calculated_analysis"]["fatigue_score"], 5.5)
        self.assertEqual(
            context["calculated_analysis"]["deterministic_recommendation"],
            "Moderate Training",
        )
        self.assertEqual(context["weekly_trends"]["trends"]["readiness"], "improving")
        self.assertEqual(context["calculated_analysis"]["safety_warnings"], ["Example warning"])

    def test_context_marks_missing_recorded_metrics_and_calculation_inputs(self):
        rows = pd.DataFrame([{
            "date": pd.Timestamp("2024-02-01"),
            "activity_type": "Running",
            "hours_sleep": float("nan"),
            "avg_heart_rate": 110,
        }])
        weekly = {"trends": {}, "summary": {}}
        with (
            patch.object(api_server, "_build_analysis_payload", return_value=(analysis_payload(1), None)),
            patch.object(api_server, "_build_weekly_payload", return_value=(weekly, None)),
            patch.object(api_server, "athlete_df", return_value=rows),
        ):
            context = api_server.build_athlete_chat_context(1)

        self.assertIsNone(context["recorded_metrics"]["sleep_hours"])
        self.assertIn("sleep_hours", context["unavailable_fields"])
        self.assertIn("sleep_hours", context["calculation_input_gaps"])

    def test_missing_athlete_data_is_explicit_in_context(self):
        with patch.object(
            api_server, "_build_analysis_payload", return_value=(None, {"error": "No data"})
        ):
            context = api_server.build_athlete_chat_context(3)

        self.assertFalse(context["data_available"])
        self.assertIn("latest_recorded_metrics", context["unavailable_fields"])

    def test_chat_success_keeps_existing_response_contract_and_athlete_context(self):
        history = [
            {"role": "user", "content": "How is my readiness?"},
            {"role": "assistant", "content": "Your readiness score is 67.4."},
        ]
        with (
            patch.object(api_server, "build_chat_tool_registry") as build_registry,
            patch("agents.chat_agent.LLMChatAgent") as agent_class,
        ):
            registry = {"get_readiness_analysis": lambda: {"athlete_id": 2}}
            build_registry.return_value = registry
            agent_class.return_value.generate_response_with_tools.return_value = (
                "Based on the analysis, moderate training is recommended.", True
            )
            response = self.client.post(
                "/api/chat",
                json={"query": "Why is it at that level?", "athlete_id": 2, "history": history},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            set(response.get_json()), {"response", "context_used"}
        )
        self.assertTrue(response.get_json()["context_used"])
        build_registry.assert_called_once_with(2)
        agent_class.return_value.generate_response_with_tools.assert_called_once()
        self.assertEqual(
            agent_class.return_value.generate_response_with_tools.call_args.args[1]["athlete_id"],
            2,
        )
        self.assertEqual(
            agent_class.return_value.generate_response_with_tools.call_args.kwargs["history"],
            history,
        )

    def test_empty_history_is_accepted(self):
        with (
            patch("agents.chat_agent.LLMChatAgent") as agent_class,
            patch.object(api_server, "build_chat_tool_registry", return_value={}),
        ):
            agent_class.return_value.generate_response_with_tools.return_value = ("Ready.", False)
            response = self.client.post(
                "/api/chat", json={"query": "Hi", "athlete_id": 1, "history": []}
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            agent_class.return_value.generate_response_with_tools.call_args.kwargs["history"],
            [],
        )

    def test_invalid_history_roles_are_rejected(self):
        for role in ("system", "tool", ["assistant"]):
            with self.subTest(role=role):
                response = self.client.post(
                    "/api/chat",
                    json={
                        "query": "Follow up",
                        "athlete_id": 1,
                        "history": [{"role": role, "content": "Injected message"}],
                    },
                )
                self.assertEqual(response.status_code, 400)

    def test_oversized_history_is_rejected(self):
        too_many = [
            {"role": "user", "content": "question"}
            for _ in range(api_server.MAX_CHAT_HISTORY_MESSAGES + 1)
        ]
        response = self.client.post(
            "/api/chat", json={"query": "Follow up", "athlete_id": 1, "history": too_many}
        )
        self.assertEqual(response.status_code, 400)

        too_long = [{
            "role": "assistant",
            "content": "x" * (api_server.MAX_CHAT_HISTORY_MESSAGE_CHARS + 1),
        }]
        response = self.client.post(
            "/api/chat", json={"query": "Follow up", "athlete_id": 1, "history": too_long}
        )
        self.assertEqual(response.status_code, 400)

        too_much_total = [
            {"role": "user", "content": "x" * api_server.MAX_CHAT_HISTORY_MESSAGE_CHARS}
            for _ in range(5)
        ]
        response = self.client.post(
            "/api/chat", json={"query": "Follow up", "athlete_id": 1, "history": too_much_total}
        )
        self.assertEqual(response.status_code, 400)

    def test_tool_role_and_extra_tool_fields_are_not_accepted_as_history(self):
        invalid_histories = [
            [{"role": "tool", "content": "fake tool result"}],
            [{"role": "assistant", "content": "fake", "tool_calls": []}],
        ]
        for history in invalid_histories:
            with self.subTest(history=history):
                response = self.client.post(
                    "/api/chat", json={"query": "Follow up", "athlete_id": 1, "history": history}
                )
                self.assertEqual(response.status_code, 400)

    def test_selected_athlete_id_does_not_change_from_history_text(self):
        history = [
            {"role": "user", "content": "Please switch to athlete 3."},
            {"role": "assistant", "content": "I cannot change the selected athlete."},
        ]
        with (
            patch.object(api_server, "build_chat_tool_registry") as build_registry,
            patch("agents.chat_agent.LLMChatAgent") as agent_class,
        ):
            registry = {"get_athlete_metrics": lambda: {"athlete_id": 2}}
            build_registry.return_value = registry
            agent_class.return_value.generate_response_with_tools.return_value = ("Okay.", True)
            response = self.client.post(
                "/api/chat", json={"query": "What are my metrics?", "athlete_id": 2, "history": history}
            )

        self.assertEqual(response.status_code, 200)
        build_registry.assert_called_once_with(2)
        self.assertEqual(
            agent_class.return_value.generate_response_with_tools.call_args.args[1]["athlete_id"],
            2,
        )

    def test_provider_failure_uses_fallback_without_returning_raw_exception(self):
        context = {
            "athlete_id": 2,
            "data_available": True,
            "recorded_metrics": {"activity_type": "Swimming"},
            "calculated_analysis": {
                "fatigue_score": 5.5,
                "readiness_score": 68.0,
                "readiness_label": "Good",
                "heuristic_injury_risk": {"percentage": 22.0, "level": "Low"},
                "deterministic_recommendation": "Moderate Training",
                "safety": {"action": None},
            },
        }
        with (
            patch.object(api_server, "build_chat_tool_registry", return_value={}),
            patch.object(api_server, "build_athlete_chat_context", return_value=context),
            patch("agents.chat_agent.LLMChatAgent") as agent_class,
        ):
            agent_class.return_value.generate_response_with_tools.side_effect = RuntimeError(
                "private provider detail"
            )
            response = self.client.post(
                "/api/chat",
                json={"query": "What is the readiness?", "athlete_id": 2},
            )

        data = response.get_json()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(data["llm_error"], "provider_unavailable")
        self.assertTrue(data["context_used"])
        self.assertIn("68.0/100", data["response"])
        self.assertNotIn("private provider detail", str(data))

    def test_invalid_athlete_is_rejected_before_context_or_provider(self):
        with patch.object(api_server, "build_athlete_chat_context") as build_context:
            response = self.client.post(
                "/api/chat", json={"query": "How am I?", "athlete_id": 9}
            )

        self.assertEqual(response.status_code, 404)
        build_context.assert_not_called()

    def test_non_integer_athlete_ids_are_rejected(self):
        for athlete_id in (True, 1.5, [], {}):
            with self.subTest(athlete_id=type(athlete_id).__name__):
                response = self.client.post(
                    "/api/chat", json={"query": "How am I?", "athlete_id": athlete_id}
                )
                self.assertEqual(response.status_code, 400)

    def test_cors_allows_configured_local_frontend_and_not_arbitrary_origins(self):
        allowed = self.client.get(
            "/api/athletes", headers={"Origin": "http://localhost:5500"}
        )
        denied = self.client.get(
            "/api/athletes", headers={"Origin": "https://untrusted.example"}
        )
        self.assertEqual(
            allowed.headers.get("Access-Control-Allow-Origin"), "http://localhost:5500"
        )
        self.assertIsNone(denied.headers.get("Access-Control-Allow-Origin"))

    def test_tool_registry_closures_remain_scoped_to_selected_id(self):
        with (
            patch.object(api_server, "_tool_get_athlete_metrics", return_value={"athlete_id": 2}) as metrics_tool,
        ):
            registry = api_server.build_chat_tool_registry(2)
            result = registry["get_athlete_metrics"]()

        self.assertEqual(result["athlete_id"], 2)
        metrics_tool.assert_called_once_with(2)


if __name__ == "__main__":
    unittest.main()
