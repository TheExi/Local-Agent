from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
import httpx

from local_agent.app_factory import build_pipeline
from local_agent.config import Settings
from local_agent.models.chat import AgentReply, ChatRequest

app = FastAPI(title="Local Agent MVP", version="0.1.0")
settings = Settings.from_env()
pipeline = build_pipeline(settings)
UI_PATH = Path(__file__).parent / "ui" / "index.html"


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return UI_PATH.read_text(encoding="utf-8")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/runtime/status")
async def runtime_status() -> dict[str, object]:
    payload: dict[str, object] = {
        "llm_backend": settings.llm_backend,
        "embedding_backend": settings.embedding_backend,
        "model": settings.model,
        "embedding_model": settings.embedding_model,
        "ollama_base_url": settings.ollama_base_url,
        "ollama_online": False,
        "ollama_models": [],
    }
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags")
            response.raise_for_status()
            tags = response.json()
    except Exception as exc:
        payload["ollama_error"] = str(exc)
    else:
        payload["ollama_online"] = True
        payload["ollama_models"] = [model.get("name") for model in tags.get("models", [])]
    return payload


@app.post("/chat", response_model=AgentReply)
async def chat(request: ChatRequest) -> AgentReply:
    return await pipeline.run(request.message)
