from __future__ import annotations

import httpx

from local_agent.models.embedding import EmbeddingProvider
from local_agent.models.llm import LLMProvider


class OllamaLLMProvider(LLMProvider):
    def __init__(self, model: str, base_url: str = "http://localhost:11434"):
        self.model = model
        self.base_url = base_url.rstrip("/")

    async def generate(self, prompt: str) -> str:
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(
                f"{self.base_url}/api/generate",
                json={"model": self.model, "prompt": prompt, "stream": False},
            )
            response.raise_for_status()
            payload = response.json()
        return str(payload.get("response", "")).strip()


class OllamaEmbeddingProvider(EmbeddingProvider):
    def __init__(self, model: str, base_url: str = "http://localhost:11434"):
        self.model = model
        self.base_url = base_url.rstrip("/")

    def embed(self, text: str) -> list[float] | None:
        text = text.strip()
        if not text:
            return None
        with httpx.Client(timeout=60) as client:
            response = client.post(
                f"{self.base_url}/api/embed",
                json={"model": self.model, "input": text},
            )
            response.raise_for_status()
            payload = response.json()
        embeddings = payload.get("embeddings") or []
        if not embeddings:
            return None
        return [float(value) for value in embeddings[0]]
