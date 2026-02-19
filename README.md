# Academic Refinery — MVP Workspace

This repository contains a minimal skeleton to implement the MVP described in `MVP.md`.

Setup (backend, uv):

1. Create a virtual environment and sync dependencies:

```bash
cd backend
uv venv
uv sync
```

2. Run the backend locally:

```bash
uv run uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

The backend exposes:
- `GET /health` — basic health check
- `POST /upload` — accepts a `.docx` upload and returns a parsed JSON document state

Setup (frontend):

1. Install Node dependencies and run dev server:

```bash
cd frontend
npm install
npm run dev
```

2. The frontend skeleton will run on Vite's default port (usually `5173`).

Notes:
- Add your OpenRouter env vars when you integrate the LLM features:
  - `OPENROUTER_API_KEY`
  - `OPENROUTER_MODEL`
  - Optional: `OPENROUTER_BASE_URL` (defaults to `https://openrouter.ai/api/v1`)
- Current status: backend upload + parsing exists; next step is frontend upload + preview rendering.
