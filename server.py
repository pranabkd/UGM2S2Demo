import os
from fastapi import FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from openai import OpenAI
import configparser



# -----------------------------
# Load config.ini
# -----------------------------
config = configparser.ConfigParser()
config.read("config.ini")

OPENAI_API_KEY = config.get("openai", "api_key")
WORKFLOW_ID = config.get("openai", "workflow_id")

# workflow_version is optional
#WORKFLOW_VERSION = config.get("openai", "workflow_version", fallback=None)

client = OpenAI(api_key=OPENAI_API_KEY)

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # Vite frontend
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class SessionRequest(BaseModel):
    user_id: str


@app.post("/api/chatkit/session")
def create_chatkit_session(body: SessionRequest):
    try:
        workflow = {"id": WORKFLOW_ID}

        # Pin a specific published version if you want stable prod behavior.
        # if WORKFLOW_VERSION:
        #     workflow["version"] = WORKFLOW_VERSION

        # Optional: if your workflow uses state variables, pass them here.
        # workflow["state_variables"] = {
        #     "region": "IN",
        #     "environment": "prod"
        # }

        session = client.beta.chatkit.sessions.create(
            user=body.user_id,
            workflow=workflow,
            # Optional session controls:
            rate_limits={"max_requests_per_1_minute": 20},
            expires_after={"anchor": "created_at", "seconds": 600},
            chatkit_configuration={
                "history": {"enabled": True, "recent_threads": 10},
                "file_upload": {"enabled": False},
                "automatic_thread_titling": {"enabled": True},
            },
        )

        # print("SESSION:", session)
        # print("CLIENT_SECRET:", session.client_secret)


        return {"client_secret": session.client_secret}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))