# Governed Responsible AI Copilot v2 Architecture

## Purpose

This project deploys the published OpenAI Agent Builder workflow **Governed Responsible AI Copilot v2** through an OpenAI ChatKit chat interface.

The application has two runtime parts:

- **FastAPI backend** at the repository root: creates short-lived ChatKit sessions using the server-side OpenAI API key and the published workflow ID.
- **React frontend** under `frontend-app`: renders the ChatKit UI and asks the backend for a client secret whenever ChatKit needs a session.

The backend does not run the agent workflow itself. It brokers a secure ChatKit session. After the frontend receives the session client secret, ChatKit connects the browser session to the OpenAI-hosted workflow.

## Repository Map

| Path | Responsibility |
| --- | --- |
| `server.py` | FastAPI app exposing `POST /api/chatkit/session`; calls `client.beta.chatkit.sessions.create(...)`. |
| `config.ini` | Local configuration for OpenAI API key, workflow ID, and intended workflow version. The API key must remain server-side. |
| `environment.yml` | Python environment definition, including FastAPI, Uvicorn, Pydantic, and the OpenAI Python SDK. |
| `frontend-app/src/App.tsx` | Mounts `GovernedPolicyChat`. |
| `frontend-app/src/components/GovernedPolicyChat.tsx` | Configures `useChatKit`, fetches the backend session secret, and renders `<ChatKit />`. |
| `frontend-app/index.html` | Loads the hosted ChatKit browser script from `https://cdn.platform.openai.com/deployments/chatkit/chatkit.js`. |
| `frontend-app/package.json` | React/Vite app dependencies, including `@openai/chatkit-react`. |

## Runtime Components

### React Chat Frontend

The frontend is a Vite React app. Its main chat component imports:

```tsx
import { ChatKit, useChatKit } from "@openai/chatkit-react";
```

`useChatKit` is configured with an `api.getClientSecret(...)` callback. ChatKit invokes this callback when it needs a valid session credential. The callback calls:

```http
POST http://localhost:8000/api/chatkit/session
Content-Type: application/json
```

with a demo user payload:

```json
{
  "user_id": "demo_user_001"
}
```

The backend response is expected to contain:

```json
{
  "client_secret": "..."
}
```

The component returns that `client_secret` to the ChatKit React library, then renders:

```tsx
<ChatKit control={control} />
```

The visible chat area is currently sized by a wrapper `<div>` with `height: "80vh"` and `width: "100%"`.

### ChatKit Interface

ChatKit provides the embedded chat experience in the browser. In this application it is used in the recommended hosted pattern:

1. The React component renders the ChatKit UI.
2. ChatKit asks the application for an ephemeral client secret.
3. The application backend creates a ChatKit session for a specific end user and workflow.
4. ChatKit uses the client secret to communicate with OpenAI-hosted ChatKit services.
5. User messages are routed to the Agent Builder workflow associated with the session.

The ChatKit script is loaded in `frontend-app/index.html`:

```html
<script
  src="https://cdn.platform.openai.com/deployments/chatkit/chatkit.js"
  async>
</script>
```

The `@openai/chatkit-react` package supplies the React binding used by `GovernedPolicyChat.tsx`.

### FastAPI Server

The backend is intentionally small. It performs the sensitive server-side work that the browser must not do:

- Reads the OpenAI API key and workflow ID from `config.ini`.
- Creates an OpenAI SDK client with the API key.
- Allows browser requests from the Vite development origin `http://localhost:5173`.
- Exposes `POST /api/chatkit/session`.
- Creates a ChatKit session using the configured Agent Builder workflow.
- Returns only the ephemeral `client_secret` to the browser.

The key server call is:

```python
session = client.beta.chatkit.sessions.create(
    user=body.user_id,
    workflow={"id": WORKFLOW_ID},
    rate_limits={"max_requests_per_1_minute": 20},
    expires_after={"anchor": "created_at", "seconds": 600},
    chatkit_configuration={
        "history": {"enabled": True, "recent_threads": 10},
        "file_upload": {"enabled": False},
        "automatic_thread_titling": {"enabled": True},
    },
)
```

The backend returns:

```python
return {"client_secret": session.client_secret}
```

### Agent Builder Workflow

The Agent Builder workflow is OpenAI-hosted and already published as **Governed Responsible AI Copilot v2**.

The local application references it through the configured `workflow_id`. The OpenAI ChatKit session binds the user session to that workflow:

```python
workflow = {"id": WORKFLOW_ID}
```

The current `config.ini` also contains a `workflow_version` value, but `server.py` has the workflow-version code commented out. As written, the app uses the workflow ID and lets ChatKit resolve the latest deployed workflow version. To pin production behavior to a specific published version, the server can read `workflow_version` and include it in the `workflow` object:

```python
workflow = {"id": WORKFLOW_ID, "version": WORKFLOW_VERSION}
```

## End-to-End Request Flow

```mermaid
sequenceDiagram
    actor User
    participant React as React App<br/>GovernedPolicyChat
    participant ChatKit as ChatKit UI/SDK
    participant API as FastAPI Server<br/>/api/chatkit/session
    participant OpenAI as OpenAI ChatKit API
    participant Workflow as Agent Builder Workflow<br/>Governed Responsible AI Copilot v2

    User->>React: Opens the app in browser
    React->>ChatKit: Mounts ChatKit with control object
    ChatKit->>React: Requests client secret via getClientSecret()
    React->>API: POST /api/chatkit/session { user_id }
    API->>OpenAI: Create ChatKit session<br/>user + workflow ID + session config
    OpenAI-->>API: ChatKit session with client_secret
    API-->>React: { client_secret }
    React-->>ChatKit: Returns client_secret
    User->>ChatKit: Sends chat message
    ChatKit->>OpenAI: Sends message using session credential
    OpenAI->>Workflow: Invokes published Agent Builder workflow
    Workflow-->>OpenAI: Model/tool/workflow result
    OpenAI-->>ChatKit: Streams or returns assistant response
    ChatKit-->>User: Displays response in chat
```

## Session Configuration

Each backend-created ChatKit session currently has these runtime controls:

| Setting | Current Value | Effect |
| --- | --- | --- |
| `user` | Request body `user_id` | Scopes the ChatKit session and history to an application user. |
| `workflow.id` | `config.ini` `workflow_id` | Selects the published Agent Builder workflow. |
| `rate_limits.max_requests_per_1_minute` | `20` | Allows up to 20 requests per minute for the session. |
| `expires_after.seconds` | `600` | Session client secret expires 10 minutes after creation. |
| `history.enabled` | `true` | Enables ChatKit history. |
| `history.recent_threads` | `10` | Surfaces up to 10 recent threads. |
| `file_upload.enabled` | `false` | Disables file upload in the ChatKit session. |
| `automatic_thread_titling.enabled` | `true` | Allows ChatKit to automatically title threads. |

## Security Boundary

The main security boundary is between browser-safe session credentials and server-only OpenAI credentials.

- The OpenAI API key belongs only on the FastAPI server.
- The React app never receives the OpenAI API key.
- The React app receives only a short-lived ChatKit `client_secret`.
- `user_id` should come from the application authentication layer in production, not from a hardcoded browser value.
- CORS is currently configured for local development only: `http://localhost:5173`.
- `config.ini` currently stores secrets in plaintext. For production, move the API key to environment variables or a secret manager and avoid committing it to source control.

## Local Development Topology

```text
Browser
  |
  | http://localhost:5173
  v
Vite React App
  |
  | POST http://localhost:8000/api/chatkit/session
  v
FastAPI Server
  |
  | OpenAI Python SDK
  | POST /v1/chatkit/sessions
  v
OpenAI ChatKit + Agent Builder Workflow
```

Typical local ports:

- React/Vite frontend: `http://localhost:5173`
- FastAPI backend: `http://localhost:8000`

## Production Considerations

Before production deployment, tighten the following:

- Replace the hardcoded frontend `user_id` with the authenticated application user's stable ID.
- Move `OPENAI_API_KEY` out of `config.ini` into environment variables or managed secrets.
- Restrict CORS to the deployed frontend origin.
- Decide whether to pin `workflow_version` for repeatable production behavior.
- Add authentication and authorization to `POST /api/chatkit/session` so arbitrary clients cannot mint sessions.
- Avoid returning raw exception details from the backend in production responses.
- Add observability around session creation failures, rate-limit events, and workflow traces.
- Review data retention, history, and file-upload settings against governance requirements.

## References

- OpenAI ChatKit guide: https://platform.openai.com/docs/guides/chatkit
- OpenAI Agent Builder guide: https://platform.openai.com/docs/guides/agent-builder
- OpenAI ChatKit session API reference: https://platform.openai.com/docs/api-reference/chatkit/sessions/create
