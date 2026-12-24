# AthleteIQ LLM Tool Calling

AthleteIQ's `/api/chat` endpoint uses local Groq function calling. The model can request athlete data, but only registered Python functions retrieve it and only for the athlete ID supplied with the request.

## Available tools

| Tool | Returns |
|---|---|
| `get_athlete_metrics` | Latest recorded metrics and the existing Python-calculated fatigue, readiness, heuristic injury-risk estimate, recommendation, and safety result. |
| `get_readiness_analysis` | The existing deterministic analysis payload, including metric components, utility, agent results, final recommendation, and safety information. |
| `get_weekly_summary` | The existing recent session history, trend directions, and summary totals. |

The tools reuse `_build_analysis_payload()`, `_build_weekly_payload()`, and `compute_metrics_for_row()` in `api_server.py`. They do not maintain separate calculation formulas.

## Request lifecycle

1. The API validates the requested athlete ID against the application's known IDs (1–3).
2. The API sends the question, the selected ID, system instructions, and the three tool schemas to Groq. It does not preload the athlete's detailed context.
3. Groq may request a function by name. The application checks that the name is allow-listed and that its arguments are valid. The current tools accept no arguments; their Python closures are already bound to the selected ID.
4. The application executes the matching Python function and sends its JSON result back as a `tool` message with the matching call ID.
5. The model may request another tool, up to four tool rounds and eight total calls, or return a final answer.
6. Tool results are limited to 8,000 characters each. Oversized output becomes a short error result rather than being forwarded in full.
7. If a tool result includes `STOP TRAINING` or `FORCE RECOVERY`, Python replaces any conflicting model answer with a fixed response containing the deterministic action and recommendation.

Example of the protocol (illustrative payload):

```text
Groq assistant tool call:
  name: get_readiness_analysis
  arguments: {}
  call ID: call_readiness_1

Python executes the registered function scoped to athlete ID 2 and returns:
  role: tool
  tool_call_id: call_readiness_1
  content: {"athlete_id": 2, "final_recommendation": "...", "agents": {...}}

Groq then receives that tool message and writes the user-facing explanation.
```

## Responsibility split

- **LLM:** Understand the question, choose among the provided tools, and explain returned facts in plain language.
- **Python:** Validate the request and tool arguments, restrict athlete scope, load recorded data, calculate metrics, generate recommendations, apply safety rules, and cap tool output.
- **Groq:** Hosts the model. The API key stays in `GROQ_API_KEY`; it is not passed to the browser.

The injury-risk value is a project heuristic, not a clinically validated prediction. The model is instructed not to diagnose or override deterministic safety decisions.

## Security limits

- Tool execution uses a fixed name-to-function registry. The model cannot submit Python, choose a module, or execute arbitrary code.
- `eval()` and `exec()` are not used.
- Tool arguments must be a JSON object with no fields. In particular, the model cannot pass a different athlete ID.
- Unknown tools, malformed arguments, tool exceptions, and oversized results become bounded error messages returned to the model.
- The loop stops after four tool rounds and eight tool calls. The application rejects extra requests even if the model continues asking.
- The current frontend does not have backend authentication. The athlete ID is the ID selected in the API request; this tool scope prevents a model-generated ID switch but is not an authentication boundary.
- Conversation history is held in browser memory and sent with each `/api/chat` request. The server does not persist it; refresh or Clear resets it, and coach athlete changes clear it.

## Run tests

The tests mock Groq completions and do not need an API key or a network request:

```bash
.venv/bin/python -m unittest discover -s tests -v
```

The active model identifier configured in `agents/chat_agent.py` is `openai/gpt-oss-120b`. SDK and model availability can change; live evaluation verifies the current configured integration against the provider.
