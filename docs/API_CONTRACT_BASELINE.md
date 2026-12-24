# Current Flask API contract

The frontend in `frontend/` uses the following routes from `api_server.py`.

## `GET /api/athletes`

Returns `{"athletes": [...]}` for available supported IDs 1, 2, and 3. Each
entry includes `id`, `name`, `sport`, `latest_date`, fatigue/readiness scores,
readiness label, heuristic risk percentage and level, and latest activity type.

## `GET` and `POST /api/athlete/<athlete_id>/analysis`

Returns deterministic analysis for one supported athlete. The coach dashboard
may pass `goal` and `risk_type` query parameters. The payload includes latest
metrics, agent outputs, safety action/warnings, nutrition suggestions, and the
final recommendation. `GET` accepts optional `goal` and `risk_type` query
parameters. `POST` accepts temporary overrides for `hours_sleep`,
`avg_heart_rate`, `resting_heart_rate`, `stress_level`, `hydration_level`,
`daily_steps`, and `intensity`, and recalculates without changing the CSV or
persisting the submitted values. An invalid body/value returns HTTP 400; an
unknown or unavailable athlete returns a JSON error with HTTP 404.

## `GET /api/athlete/<athlete_id>/weekly`

Returns recent session arrays, trend labels, and summary totals for one supported
athlete. An unknown or unavailable athlete returns a JSON error with HTTP 404.

## `POST /api/chat`

Request:

```json
{
  "query": "How is my readiness?",
  "athlete_id": 1,
  "history": []
}
```

`history` is optional and accepts only user/assistant messages. It is bounded by
message count and character limits. The response contains `response` and
`context_used`; when the provider fails, it can also contain
`"llm_error": "provider_unavailable"` and a deterministic fallback response.
Invalid requests return a JSON `error` and an appropriate 400 or 404 status.

Only IDs 1, 2, and 3 are supported. The server uses locally loaded CSV data and
does not provide authentication or authorization. There are no `/api/analyze` or
`/api/team` endpoints in the current application.
