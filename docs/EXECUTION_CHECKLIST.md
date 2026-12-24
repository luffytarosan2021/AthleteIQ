# Local verification checklist

Use this checklist when reviewing the current static frontend and Flask API.
The old planning checklist referenced endpoints that are not present in the
current application; the route contract is in `API_CONTRACT_BASELINE.md`.

## Setup and launch

- [ ] Install `requirements.txt` in `.venv`.
- [ ] Add `GROQ_API_KEY` to a local `.env` for live chat (optional for tests).
- [ ] Start `.venv/bin/python api_server.py` from the repository root.
- [ ] Serve `frontend/` on port 5500 and open `http://localhost:5500/`.
- [ ] Confirm login/signup are treated as UI simulation, not authentication.

## API and dashboard behavior

- [ ] `GET /api/athletes` returns the available supported athletes.
- [ ] `GET /api/athlete/<id>/analysis` and `/weekly` return current CSV-derived data.
- [ ] Athlete and coach dashboards load and display selected athlete data.
- [ ] `POST /api/chat` accepts a question with empty and populated valid history.
- [ ] Chat tool calls remain scoped to the submitted supported athlete ID.
- [ ] Clear chat and coach athlete switching reset in-page chat history.
- [ ] Invalid IDs, messages, and history return JSON errors.

## Automated checks

```bash
.venv/bin/python -m unittest discover -s tests -v
for file in frontend/assets/*.js frontend/js/*.js; do node --check "$file"; done
.venv/bin/python evaluations/run_evaluations.py --mode mocked
```

The mocked evaluation does not contact Groq and does not measure LLM answer
quality. A live evaluation requires a configured key and network access.
