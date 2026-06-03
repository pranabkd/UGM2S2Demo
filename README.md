# Governed Responsible AI Copilot v2 ChatKit Demo

This project deploys a published OpenAI Agent Builder workflow through an OpenAI ChatKit interface.

It contains:

- A FastAPI backend at the repository root.
- A React/Vite ChatKit frontend under `frontend-app`.

## Local Configuration

The real `config.ini` file is intentionally ignored by Git because it contains the OpenAI API key.

Create a local copy from the safe template:

```bash
cp config.ini.example config.ini
```

Then edit `config.ini` with your local values:

```ini
[openai]
api_key = YOUR_OPENAI_API_KEY
workflow_id = YOUR_AGENT_BUILDER_WORKFLOW_ID
workflow_version = v1
```

## Backend

Run the FastAPI server from the repository root:

```bash
uvicorn server:app --reload --host 0.0.0.0 --port 8000
```

The backend exposes:

```text
POST /api/chatkit/session
```

## Frontend

Run the React app from `frontend-app`:

```bash
npm install
npm run dev
```

The app expects:

- Frontend: `http://localhost:5173`
- Backend: `http://localhost:8000`

## Documentation

- `ARCHITECTURE.md`
- `FASTAPI_SERVER_WORKFLOW.md`
- `FRONTEND_CHAT_APP_WORKFLOW.md`
