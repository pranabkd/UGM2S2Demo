# FastAPI Server Code Workflow

## Scope

This document explains how the FastAPI server in `server.py` works. The server's responsibility is to create ChatKit sessions for the React frontend without exposing the OpenAI API key to the browser.

The server is a session broker. It does not directly render chat UI and does not execute the Agent Builder workflow itself.

## File Under Discussion

| File | Role |
| --- | --- |
| `server.py` | Defines the FastAPI app, CORS policy, request model, and ChatKit session endpoint. |
| `config.ini` | Supplies the OpenAI API key and Agent Builder workflow ID. |
| `environment.yml` | Defines the Python runtime and package dependencies. |

## Startup Workflow

### 1. Python imports are loaded

`server.py` imports:

```python
import os
from fastapi import FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from openai import OpenAI
import configparser
```

Current notes:

- `FastAPI`, `HTTPException`, `CORSMiddleware`, `BaseModel`, `OpenAI`, and `configparser` are used.
- `os` and `Header` are imported but not currently used.

### 2. `config.ini` is read

The server creates a `ConfigParser` instance and reads the root-level `config.ini`:

```python
config = configparser.ConfigParser()
config.read("config.ini")
```

The current code then reads:

```python
OPENAI_API_KEY = config.get("openai", "api_key")
WORKFLOW_ID = config.get("openai", "workflow_id")
```

These values are loaded once when the module starts. If `config.ini` changes while the server is already running, the running process will not automatically reload those values.

### 3. OpenAI SDK client is created

The OpenAI Python SDK client is initialized with the server-side API key:

```python
client = OpenAI(api_key=OPENAI_API_KEY)
```

This is the sensitive credential boundary. The API key is used only by the backend process. The frontend receives only the short-lived ChatKit session `client_secret`.

### 4. FastAPI app is created

```python
app = FastAPI()
```

This object is the ASGI application that Uvicorn runs.

### 5. CORS middleware is registered

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

This allows the Vite development frontend at `http://localhost:5173` to call the backend at `http://localhost:8000`.

For production, `allow_origins` should be changed to the deployed frontend origin.

## Request Model Workflow

The request body for session creation is defined with Pydantic:

```python
class SessionRequest(BaseModel):
    user_id: str
```

FastAPI uses this model to:

- Parse incoming JSON.
- Validate that `user_id` is present and is a string.
- Pass the parsed object into the route function as `body`.

Expected request body:

```json
{
  "user_id": "demo_user_001"
}
```

If `user_id` is missing or has an incompatible shape, FastAPI returns a validation error before the route body runs.

## Endpoint Workflow

The server exposes one application endpoint:

```python
@app.post("/api/chatkit/session")
def create_chatkit_session(body: SessionRequest):
```

### Step 1. Receive frontend request

The React app calls:

```http
POST http://localhost:8000/api/chatkit/session
Content-Type: application/json
```

with:

```json
{
  "user_id": "demo_user_001"
}
```

FastAPI validates this body against `SessionRequest`.

### Step 2. Build workflow selector

The endpoint starts by constructing a workflow object:

```python
workflow = {"id": WORKFLOW_ID}
```

This tells OpenAI which published Agent Builder workflow should power the ChatKit session.

Current behavior:

- The workflow ID comes from `config.ini`.
- `workflow_version` exists in `config.ini`, but the server does not currently use it.
- Since no version is passed, ChatKit resolves the latest deployed workflow version.

Optional version-pinned behavior is already sketched in comments:

```python
# if WORKFLOW_VERSION:
#     workflow["version"] = WORKFLOW_VERSION
```

### Step 3. Create ChatKit session

The endpoint calls the OpenAI Python SDK:

```python
session = client.beta.chatkit.sessions.create(
    user=body.user_id,
    workflow=workflow,
    rate_limits={"max_requests_per_1_minute": 20},
    expires_after={"anchor": "created_at", "seconds": 600},
    chatkit_configuration={
        "history": {"enabled": True, "recent_threads": 10},
        "file_upload": {"enabled": False},
        "automatic_thread_titling": {"enabled": True},
    },
)
```

Parameter meanings:

| Parameter | Source | Purpose |
| --- | --- | --- |
| `user` | `body.user_id` | Identifies the end user for session scoping and history. |
| `workflow` | `WORKFLOW_ID` from config | Selects the Agent Builder workflow. |
| `rate_limits` | Hardcoded in `server.py` | Allows up to 20 requests per minute for this session. |
| `expires_after` | Hardcoded in `server.py` | Expires the session 600 seconds after creation. |
| `history` | Hardcoded in `server.py` | Enables chat history and exposes up to 10 recent threads. |
| `file_upload` | Hardcoded in `server.py` | Disables file uploads. |
| `automatic_thread_titling` | Hardcoded in `server.py` | Lets ChatKit generate thread titles. |

### Step 4. Return client secret

When OpenAI returns the ChatKit session object, the server responds with:

```python
return {"client_secret": session.client_secret}
```

The frontend needs this value to initialize or refresh its ChatKit session. The frontend should not persist it as a long-term credential because it is intentionally short-lived.

### Step 5. Handle errors

The route is wrapped in:

```python
try:
    ...
except Exception as e:
    raise HTTPException(status_code=500, detail=str(e))
```

If config lookup, OpenAI API calls, authentication, network access, or session creation fail, the endpoint returns HTTP 500 with the exception string in `detail`.

For production, this should be changed to log internal details server-side and return a safer generic error to the frontend.

## Server Sequence

```mermaid
sequenceDiagram
    participant Browser as React Frontend
    participant API as FastAPI /api/chatkit/session
    participant Config as config.ini
    participant OpenAI as OpenAI ChatKit API

    Note over API,Config: Startup
    API->>Config: Read api_key and workflow_id
    API->>OpenAI: Initialize SDK client with API key

    Note over Browser,OpenAI: Per session request
    Browser->>API: POST user_id
    API->>API: Validate body with SessionRequest
    API->>API: Build workflow = { id: WORKFLOW_ID }
    API->>OpenAI: Create ChatKit session
    OpenAI-->>API: Session object with client_secret
    API-->>Browser: { client_secret }
```

## Failure Paths

| Failure | Where It Happens | Current Behavior |
| --- | --- | --- |
| Missing `user_id` | FastAPI/Pydantic validation | FastAPI returns validation error. |
| Missing `config.ini` section/key | Module startup | Server startup/import fails. |
| Invalid OpenAI API key | Session creation call | Endpoint returns HTTP 500. |
| Invalid workflow ID | Session creation call | Endpoint returns HTTP 500. |
| CORS origin mismatch | Browser request | Browser blocks response. |
| OpenAI API/network issue | Session creation call | Endpoint returns HTTP 500. |

## Local Run Workflow

From the repository root, with the Python environment active:

```bash
uvicorn server:app --reload --host 0.0.0.0 --port 8000
```

The frontend expects the backend at:

```text
http://localhost:8000
```

The route can be tested with:

```bash
curl -X POST http://localhost:8000/api/chatkit/session \
  -H "Content-Type: application/json" \
  -d '{"user_id":"demo_user_001"}'
```

Expected successful response shape:

```json
{
  "client_secret": "..."
}
```

## Extension Points

Common safe extensions:

- Read the API key from an environment variable instead of `config.ini`.
- Add authentication and derive `user_id` from the authenticated user.
- Enable workflow version pinning for repeatable production behavior.
- Pass `workflow.state_variables` when the Agent Builder workflow needs environment, region, policy set, role, or tenant context.
- Add structured logging around session creation.
- Return a generic user-facing error while logging detailed exceptions internally.
- Move CORS origins into config.

## Current Development Assumptions

- Frontend runs on `http://localhost:5173`.
- Backend runs on `http://localhost:8000`.
- The `user_id` value is supplied by the frontend and is currently hardcoded.
- Session lifetime is 10 minutes.
- File uploads are disabled.
- Chat history is enabled.
- Workflow version is not pinned by the running server code.

