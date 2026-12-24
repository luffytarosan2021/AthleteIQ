# AthleteIQ — Athlete Analytics and Training Assistant

AthleteIQ is a local sports analytics demo. It loads a fitness-session CSV, runs deterministic Python calculations for fatigue, readiness, heuristic injury risk, and training recommendations, and presents the results in static athlete and coach dashboards. A Groq-powered chat assistant can call allow-listed Python tools to explain current metrics, deterministic readiness analysis, and recent trends.

## Problem

Athletes and coaches need a clear way to review recent training and recovery signals. AthleteIQ demonstrates how deterministic calculations can provide the numerical analysis while an LLM retrieves selected results and explains them in natural language. It is a software project and is not a clinical or medical system.

## Features

- Athlete and coach dashboards built with static HTML, CSS, and JavaScript.
- Deterministic fatigue, readiness, heuristic injury-risk, expected-utility, and recommendation calculations.
- Hard safety actions and final deterministic recommendations remain in Python.
- Recent-session summaries and trend labels for the supported athletes.
- Groq chat with three allow-listed Python tools.
- Bounded page-session conversation history. It is held in browser memory, sent with chat requests, cleared by the Clear button, reset on refresh, and cleared when the coach changes selected athlete. No server-side or database persistence is used.
- Fixed mocked/live evaluation cases and reports for the LLM tool-calling workflow.

## Architecture

```text
Static HTML/CSS/JavaScript dashboards
             │ HTTP requests
             ▼
       Flask API (api_server.py)
        ├── Loads CSV with pandas
        ├── Runs existing deterministic Python analysis and safety logic
        └── /api/chat → Groq chat completions
                          │ tool requests
                          ▼
             Allow-listed Python functions
             ├── get_athlete_metrics
             ├── get_readiness_analysis
             └── get_weekly_summary
```

The LLM interprets the question, selects relevant tools, and explains their returned data. Python owns calculations, athlete scoping, and safety enforcement. Tool calls accept no model-provided athlete ID; each function is bound to the ID in the API request. If Groq is unavailable, `/api/chat` returns a deterministic rule-based fallback.

## LLM engineering

- **Prompt engineering:** a structured system prompt defines role, source of truth, available tools, missing-data behavior, safety limits, history handling, and response style.
- **Context engineering:** the API fixes the selected athlete ID and the tools retrieve existing metrics, analysis, or weekly summary payloads on demand.
- **Groq function calling:** the existing Groq SDK tool-call loop validates names and empty arguments, executes only registered Python functions, and supports bounded sequential calls.
- **Python tool integration:** tool output is serialized with a size limit and returned to Groq using tool-call IDs.
- **Conversation memory:** recent user and assistant messages live only in the browser page session; the backend validates role, message count, and size. History is untrusted and does not replace fresh tool results.
- **LLM evaluation:** `evaluations/test_cases.json` contains fixed scenarios. Mocked runs verify local plumbing without evaluating model quality; live runs exercise the configured Groq model. Automated metrics are limited and manual answer review remains separate.

## Available chat tools

| Tool | Purpose |
|---|---|
| `get_athlete_metrics` | Latest recorded fields plus existing derived fatigue, readiness, and heuristic risk values. |
| `get_readiness_analysis` | Full deterministic analysis, recommendation, safety action, warnings, and recorded data. |
| `get_weekly_summary` | Recent session values, trends, and summary totals. |

## Technologies

- Python, Flask, Flask-CORS, pandas, NumPy.
- Groq Python SDK, `python-dotenv`, and `httpx`.
- Static HTML, CSS, and browser JavaScript; Node.js is only needed for optional JavaScript syntax checks.
- Streamlit remains a dependency for the older `app_original.py` entry point; the current dashboards use Flask plus static files.
- Python `unittest` for automated tests.

There is no React, FastAPI, LangChain, SQLite, or database persistence in the current dashboard/API path. Login and signup are browser-side UI simulations, not backend authentication.

## Project structure

```text
agents/             Deterministic agents and Groq chat agent
core/               Fatigue, utility, risk, and decision modules
data/               Dataset loading helpers
frontend/           Static pages, styles, shared assets, and dashboards
evaluations/        Fixed LLM cases, runner, and generated result files
tests/              Offline API, chat, and evaluation tests
docs/               Tool-calling, evaluation, and API documentation
api_server.py       Flask API and shared payload/tool builders
app_original.py     Older Streamlit entry point
dashboard/          Older dashboard assets
team_analysis.py    Existing team analysis module
health_fitness_dataset.csv
requirements.txt
```

## Data and supported athletes

The application reads `health_fitness_dataset.csv` at startup/on first access and filters records to participant IDs **1, 2, and 3**, displayed as Athlete Alpha, Athlete Beta, and Athlete Gamma. The dashboards and API only support those three IDs. The CSV is about 78 MB in this checkout and is required for the current application; it includes training and wellness fields used by the calculations. It is not an external wearable integration and the UI's login does not authenticate or protect individual records.

## Installation and setup

Python 3.10 or newer is recommended. From the project root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Copy `.env.example` to `.env` and set `GROQ_API_KEY` to a key from your Groq account for live chat. Keep `.env` local; it is ignored by `.gitignore`. Mocked tests and evaluation do not need a key. The API key is read by the backend and is not sent to frontend code.

## Run the application

Terminal 1, from the project root:

```bash
.venv/bin/python api_server.py
```

Terminal 2:

```bash
cd frontend
python3 -m http.server 5500
```

Open `http://localhost:5500/`. The frontend's `assets/config.js` points at `http://localhost:5001`. The Flask development server is bound to loopback with debug mode disabled. Local login/signup is only a UI simulation.

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/athletes` | Return supported athlete IDs and latest summary metrics. |
| `GET`, `POST` | `/api/athlete/<id>/analysis` | Return deterministic analysis for athlete 1, 2, or 3. `GET` supports optional `goal` and `risk_type`; `POST` accepts validated temporary athlete-form overrides and does not save them. |
| `GET` | `/api/athlete/<id>/weekly` | Return recent-session metrics and trend/summary values. |
| `POST` | `/api/chat` | Accept `{ "query": "...", "athlete_id": 1, "history": [] }`; return `{ "response": "...", "context_used": true }` (fallback can also include `llm_error`). |

There is no `/api/analyze` or `/api/team` route in the current Flask server. Chat history is validated and bounded; athlete IDs are restricted to the supported set. CORS allows the documented local frontend origins. The API is a local demo and does not implement authentication or authorization.

## Tests and evaluations

Run all automated tests without a live model or API key:

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Validate and run the scripted evaluation path:

```bash
.venv/bin/python evaluations/run_evaluations.py --mode mocked
```

Run actual model evaluations with the configured Groq key:

```bash
.venv/bin/python evaluations/run_evaluations.py --mode live
```

Both modes save a timestamped JSON report under `evaluations/`; `--output /path/to/results.json` selects a different path. Mocked mode executes the real local tool registry with scripted provider responses. Its metrics are not model-quality results. Live results are snapshots for a specific model, prompt, and fixture version. See [docs/LLM_EVALUATION.md](docs/LLM_EVALUATION.md) and [docs/LLM_TOOL_CALLING.md](docs/LLM_TOOL_CALLING.md).

Optional syntax checks, if Node.js is installed:

```bash
for file in frontend/assets/*.js frontend/js/*.js; do node --check "$file"; done
```

## Limitations and safety

- Injury-risk percentages are project heuristics and are **not clinically validated predictions**. AthleteIQ does not diagnose injuries or medical conditions.
- Deterministic Python safety decisions are the authority; the LLM cannot replace them. Dataset metrics and recommendations are not medical advice.
- This project has no backend authentication, authorization, database, or persistent chat memory. Do not expose the demo with real private athlete data.
- The Groq service receives chat questions, validated conversation history, and tool results needed to answer them. Avoid sending sensitive personal information.
- The included CSV is a fixed dataset snapshot, not live wearable data. Results and trends reflect only the records present for participant IDs 1–3.
- LLM output remains probabilistic. Automated evaluation checks tool use and selected text patterns; human review is needed for nuanced answer quality.
