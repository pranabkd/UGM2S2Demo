# Frontend Chat App Code Workflow

## Scope

This document explains how the React frontend under `frontend-app` renders the ChatKit interface and obtains a ChatKit session secret from the FastAPI backend.

The frontend is responsible for user interface composition only. It does not hold the OpenAI API key and does not directly create ChatKit sessions through the OpenAI API.

## Files Under Discussion

| File | Role |
| --- | --- |
| `frontend-app/index.html` | Provides the root DOM node, loads the ChatKit browser script, and loads the Vite React entry module. |
| `frontend-app/src/main.tsx` | Creates the React root and renders `<App />` inside `StrictMode`. |
| `frontend-app/src/App.tsx` | Renders the `GovernedPolicyChat` component. |
| `frontend-app/src/components/GovernedPolicyChat.tsx` | Configures ChatKit, fetches the session client secret, and renders the chat UI. |
| `frontend-app/package.json` | Defines dependencies and npm scripts. |

## Browser Load Workflow

### 1. HTML shell loads

The browser receives `frontend-app/index.html`.

Important elements:

```html
<div id="root"></div>
<script type="module" src="/src/main.tsx"></script>
```

`#root` is the DOM mount point for React. The module script lets Vite load the React application.

### 2. ChatKit browser script loads

`index.html` also loads:

```html
<script
  src="https://cdn.platform.openai.com/deployments/chatkit/chatkit.js"
  async>
</script>
```

This downloads the hosted ChatKit browser runtime from OpenAI's CDN. The React package `@openai/chatkit-react` supplies React bindings that work with this runtime.

### 3. React entry point runs

`frontend-app/src/main.tsx` imports React, global CSS, and `App`:

```tsx
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
```

It then renders:

```tsx
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
```

`StrictMode` helps identify React issues during development. In development, it may intentionally invoke some lifecycle behavior more than once, so duplicate console logs can be normal.

## React Component Workflow

### 1. `App` renders the chat component

`frontend-app/src/App.tsx` is currently minimal:

```tsx
import GovernedPolicyChat from "./components/GovernedPolicyChat";

function App() {
  return <GovernedPolicyChat />;
}
```

This makes the chat interface the entire application view.

### 2. `GovernedPolicyChat` imports ChatKit

The chat component imports:

```tsx
import React from "react";
import { ChatKit, useChatKit } from "@openai/chatkit-react";
```

Current note:

- The `React` default import is present but not directly referenced in the component body. With the current JSX transform it may not be required.
- `ChatKit` renders the UI.
- `useChatKit` creates the control object that wires the UI to a ChatKit session.

### 3. `useChatKit` is configured

The component calls:

```tsx
const { control } = useChatKit({
  api: {
    async getClientSecret(existing) {
      ...
    },
  },
});
```

The `control` object returned by the hook is passed into `<ChatKit />`. This object is how the ChatKit React component knows how to initialize and manage the chat session.

### 4. ChatKit asks for a client secret

When ChatKit needs a session credential, it calls:

```tsx
async getClientSecret(existing) {
```

The `existing` argument is logged:

```tsx
console.log("getClientSecret called. existing =", existing);
```

This can help during development when checking whether ChatKit is creating a new session or refreshing/reusing session state.

### 5. Frontend calls the FastAPI backend

The callback sends a POST request:

```tsx
const res = await fetch("http://localhost:8000/api/chatkit/session", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    user_id: "demo_user_001",
  }),
});
```

Important details:

- The backend URL is hardcoded for local development.
- The request body includes a hardcoded demo user.
- The frontend does not send an OpenAI API key.
- The backend is expected to authenticate to OpenAI and mint the ChatKit session.

### 6. Frontend parses the response

The component parses JSON:

```tsx
const data = await res.json();
console.log("session response:", data);
```

Successful response shape:

```json
{
  "client_secret": "..."
}
```

Error response shape from the current FastAPI implementation:

```json
{
  "detail": "..."
}
```

### 7. Frontend handles backend failure

If the backend response is not OK:

```tsx
if (!res.ok) {
  throw new Error(data.detail || "Failed to create ChatKit session");
}
```

Throwing here tells ChatKit that session initialization failed. The exact UI behavior is then handled by the ChatKit component/runtime.

### 8. Frontend returns the client secret

On success:

```tsx
return data.client_secret;
```

This gives ChatKit the ephemeral credential it needs to communicate with OpenAI-hosted ChatKit services for this session.

### 9. ChatKit UI renders

The component renders:

```tsx
return (
  <div style={{ height: "80vh", width: "100%" }}>
    <ChatKit control={control} />
  </div>
);
```

The outer `<div>` gives the embedded chat widget a visible layout area. `ChatKit` receives the `control` object from `useChatKit`.

## Frontend Sequence

```mermaid
sequenceDiagram
    actor User
    participant HTML as index.html
    participant Main as main.tsx
    participant App as App.tsx
    participant Chat as GovernedPolicyChat
    participant Backend as FastAPI Server
    participant ChatKit as ChatKit Runtime

    User->>HTML: Open http://localhost:5173
    HTML->>HTML: Load ChatKit CDN script
    HTML->>Main: Load /src/main.tsx
    Main->>App: Render <App />
    App->>Chat: Render <GovernedPolicyChat />
    Chat->>ChatKit: useChatKit(...) creates control
    ChatKit->>Chat: Call getClientSecret(existing)
    Chat->>Backend: POST /api/chatkit/session { user_id }
    Backend-->>Chat: { client_secret }
    Chat-->>ChatKit: Return client_secret
    Chat->>ChatKit: Render <ChatKit control={control} />
    User->>ChatKit: Send and receive messages
```

## Message Workflow After Initialization

Once ChatKit has a valid `client_secret`, the frontend no longer manually sends each chat message to `server.py`.

Instead:

1. The user types into the ChatKit widget.
2. The ChatKit runtime sends the message using the session credential.
3. OpenAI routes the message to the Agent Builder workflow selected during session creation.
4. The workflow produces a response.
5. ChatKit displays the response in the embedded UI.

The FastAPI backend is involved in session creation, not in every chat turn.

## Local Run Workflow

From `frontend-app`:

```bash
npm install
npm run dev
```

The Vite app is expected at:

```text
http://localhost:5173
```

The frontend expects the backend at:

```text
http://localhost:8000/api/chatkit/session
```

## Build Workflow

The production build command in `package.json` is:

```bash
npm run build
```

This runs:

```bash
tsc -b && vite build
```

So the build performs TypeScript project compilation first, then creates the Vite production bundle.

## Failure Paths

| Failure | Where It Happens | Current Behavior |
| --- | --- | --- |
| Backend is not running | `fetch(...)` in `getClientSecret` | Request fails; ChatKit cannot initialize. |
| Backend CORS blocks frontend origin | Browser fetch layer | Browser blocks response. |
| Backend returns non-2xx | `if (!res.ok)` block | Component throws an error with `detail` or fallback text. |
| Backend returns invalid JSON | `await res.json()` | Callback throws before checking `res.ok`. |
| Missing `client_secret` | `return data.client_secret` | ChatKit receives an invalid value and initialization may fail. |
| ChatKit CDN unavailable | `index.html` script load | ChatKit runtime may not initialize correctly. |

## Current Development Assumptions

- The backend URL is hardcoded to `http://localhost:8000`.
- The user ID is hardcoded to `demo_user_001`.
- The chat widget fills a simple `80vh` by `100%` container.
- Console logging is enabled for session debugging.
- The entire app renders only the chat component.

## Extension Points

Common frontend improvements:

- Move the backend base URL into a Vite environment variable, such as `VITE_API_BASE_URL`.
- Replace the hardcoded `demo_user_001` with the authenticated user's ID.
- Add a loading or fallback UI around ChatKit session initialization.
- Remove or gate console logs for production builds.
- Add ChatKit theming and customization through `useChatKit` options.
- Expand `App.tsx` with navigation, page layout, or authenticated route guards.
- Add frontend tests around session-token error handling if the app grows beyond the current single component.

