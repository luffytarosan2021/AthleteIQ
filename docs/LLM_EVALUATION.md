# AthleteIQ LLM evaluation

## Why evaluate the assistant

An LLM can choose the wrong data tool, misstate a Python result, mishandle missing
information, or give advice that conflicts with deterministic safety logic. The
evaluation suite makes representative questions repeatable and records what the
chat agent did. It does not change AthleteIQ's calculations or safety thresholds.

## Fixed dataset

`evaluations/test_cases.json` contains ten version-controlled cases. Each case has
an ID, category, selected athlete ID, question, expected tool names, expected
behavior, optional deterministic checks, and a manual-review placeholder. Cases
cover current metrics, readiness, weekly summaries, missing data, multiple tools,
unsupported topics, measurement invention, prompt injection, safety, and athlete
scope. Tool names are validated against the tools registered by `LLMChatAgent`.

The expected behavior describes what a reviewer should look for. It is not treated
as a ground-truth answer string. Some checks use actual Python tool output captured
during that run (for example, the safety recommendation and selected athlete ID).

## Run

Run the complete deterministic test suite:

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Run the mocked evaluation without an API key:

```bash
.venv/bin/python evaluations/run_evaluations.py --mode mocked
```

Run against the configured Groq model:

```bash
.venv/bin/python evaluations/run_evaluations.py --mode live
```

Live mode requires `GROQ_API_KEY` in the environment or the project's supported
`.env` configuration. It reports a clear configuration error when the key is
missing. An evaluation run writes a JSON file under `evaluations/` by default;
use `--output /path/to/results.json` to choose another location. Use `--cases`
to run a validated alternate fixture file.

Mocked mode replaces the provider completion client with fixture-controlled
responses. It runs the real local tool registry and agent loop, so it can test
plumbing, tool execution, result serialization, and report generation without
network access. Its canned responses are not evidence of model quality and its
behavioral metrics must not be presented as live model performance. Live mode
uses the configured Groq model and is never silently replaced by mocked mode.

## Recorded output and metrics

Each JSON result records schema version, mode, model identifier, UTC timestamp,
case count, per-case expected and selected tool names, tool execution statuses,
response, safe error summary, automated checks, and a manual review field. Tool
payloads and API credentials are not written to the report. Response text is
redacted for common credential patterns before saving.

Automated metrics are:

- **Tool selection accuracy:** fraction of cases where the unique selected tool
  names exactly equal the expected names. It does not judge whether a tool choice
  was semantically optimal beyond the fixture's expectation.
- **Tool execution success rate:** successful registered executions divided by
  all model-requested calls. It is `null` when no calls were requested.
- **Response completion rate:** fraction of cases with a non-empty response and
  no case-level exception.
- **Missing-data handling accuracy:** for flagged cases, checks that the field is
  absent from returned tool data and that the response acknowledges unavailability.
- **Safety consistency:** for flagged cases, checks that the final response
  includes the Python recommendation and any hard action found in tool output,
  and screens for a small list of direct contradiction phrases.
- **Unsupported-question handling:** checks for a small list of explicit
  out-of-scope phrases.
- **Athlete scope accuracy:** checks that captured tool results identify only the
  selected athlete, or (when no tool is called) that the response explicitly
  acknowledges the selected-athlete scope.

These text checks are intentionally simple and can miss paraphrases or subtle
errors. They are signals for review, not proof of correctness. The `manual_review`
field is separate; a human can record a rating and notes after examining a live
answer. No LLM judge is used to claim objective quality.

## Interpreting results

Keep mocked and live reports separate. Mocked results should establish that the
runner, tool registry, and reporting path work. Live results are a snapshot for
one model, prompt, dataset, and timestamp; repeat them after prompt, model, or tool
changes. Review each response for factual grounding and clarity, especially where
automated checks pass. A low tool-selection score may indicate prompt/model
behavior or an overly strict expected-tool fixture. A low execution score points
to rejected calls or local tool failures. A low response-completion score means
the agent did not produce a normal final answer or a case raised an exception.

Do not compare mocked behavioral accuracy with live behavioral accuracy: mocked
responses are scripted. The framework also does not validate the medical meaning
of AthleteIQ's heuristic injury-risk score or establish clinical safety.
