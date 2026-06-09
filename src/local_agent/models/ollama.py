from __future__ import annotations

import httpx

from local_agent.models.embedding import EmbeddingProvider
from local_agent.models.llm import LLMProvider


class OllamaLLMProvider(LLMProvider):
    def __init__(self, model: str, base_url: str = "http://localhost:11434"):
        self.model = model
        self.base_url = base_url.rstrip("/")

    async def generate(self, prompt: str) -> str:
        timeout = httpx.Timeout(600.0, connect=30.0, read=600.0, write=600.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model, 
                    "prompt": prompt, 
                    "stream": False,
                    "options": {
                        "num_ctx": 2048,
                        "num_thread": 8,
                        "num_gpu": 1,
                        "temperature": 0.7,
                        "max_tokens": 1024,
                    }
                },
            )
            response.raise_for_status()
            payload = response.json()
        return str(payload.get("response", "")).strip()

    async def generate_stream(self, prompt: str):
        """Generate response with streaming."""
        timeout = httpx.Timeout(600.0, connect=30.0, read=600.0, write=600.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            async with client.stream("POST", f"{self.base_url}/api/generate",
                json={
                    "model": self.model, 
                    "prompt": prompt, 
                    "stream": True,
                    "options": {
                        "num_ctx": 2048,
                        "num_thread": 8,
                        "num_gpu": 1,
                        "temperature": 0.7,
                        "max_tokens": 1024,
                    }
                }) as response:
                response.raise_for_status()
                async for chunk in response.aiter_lines():
                    if chunk:
                        import json
                        try:
                            payload = json.loads(chunk)
                            if "response" in payload:
                                yield payload["response"]
                            if payload.get("done"):
                                break
                        except json.JSONDecodeError:
                            continue

    async def generate_stream_with_thinking(self, prompt: str):
        """Generate response with streaming, including thinking content.
        
        Yields:
            dict with keys:
                - 'type': 'thinking' | 'content' | 'done'
                - 'content': the text content
        """
        timeout = httpx.Timeout(600.0, connect=30.0, read=600.0, write=600.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            async with client.stream("POST", f"{self.base_url}/api/generate",
                json={
                    "model": self.model, 
                    "prompt": prompt, 
                    "stream": True,
                    "options": {
                        "num_ctx": 4096,
                        "num_thread": 8,
                        "num_gpu": 1,
                        "temperature": 0.7,
                        "max_tokens": 2048,
                    }
                }) as response:
                response.raise_for_status()
                async for chunk in response.aiter_lines():
                    if chunk:
                        import json
                        try:
                            payload = json.loads(chunk)
                            # Check for thinking field (some models like Qwen3 support this)
                            if "thinking" in payload and payload["thinking"]:
                                yield {"type": "thinking", "content": payload["thinking"]}
                            if "response" in payload and payload["response"]:
                                yield {"type": "content", "content": payload["response"]}
                            if payload.get("done"):
                                yield {"type": "done", "content": ""}
                                break
                        except json.JSONDecodeError:
                            continue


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