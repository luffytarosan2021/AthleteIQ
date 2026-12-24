# AthleteIQ static frontend

This directory contains the HTML, CSS, and browser JavaScript for the landing,
login/signup simulation, athlete dashboard, and coach dashboard. It calls the
Flask API configured in `assets/config.js` (default `http://localhost:5001`).

Start the backend from the repository root:

```bash
.venv/bin/python api_server.py
```

Serve this directory in a second terminal:

```bash
cd frontend
python3 -m http.server 5500
```

Open `http://localhost:5500/`. The login/signup screens only simulate a session
in browser `localStorage`; they do not authenticate with the backend. The chat
history is kept in page memory and is cleared on refresh, with the Clear button,
or when the coach changes the selected athlete.
