from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    llm_backend: str = "stub"
    embedding_backend: str = "none"
    model: str = "qwen3.5:4b"
    embedding_model: str = "bge-m3"
    ollama_base_url: str = "http://localhost:11434"
    database_path: Path = Path(".data/memory.sqlite3")
    soul_path: Path = Path("SOUL.md")
    recall_limit: int = 6
    redis_url: str = "redis://localhost:6379"
    qdrant_url: str = "http://localhost:6333"

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()
        return cls(
            llm_backend=os.getenv("LOCAL_AGENT_LLM_BACKEND", cls.llm_backend),
            embedding_backend=os.getenv(
                "LOCAL_AGENT_EMBEDDING_BACKEND",
                cls.embedding_backend,
            ),
            model=os.getenv("LOCAL_AGENT_MODEL", cls.model),
            embedding_model=os.getenv("LOCAL_AGENT_EMBEDDING_MODEL", cls.embedding_model),
            ollama_base_url=os.getenv("OLLAMA_BASE_URL", cls.ollama_base_url),
            database_path=Path(os.getenv("LOCAL_AGENT_DB", str(cls.database_path))),
            soul_path=Path(os.getenv("LOCAL_AGENT_SOUL", str(cls.soul_path))),
            recall_limit=int(os.getenv("LOCAL_AGENT_RECALL_LIMIT", str(cls.recall_limit))),
            redis_url=os.getenv("REDIS_URL", cls.redis_url),
            qdrant_url=os.getenv("QDRANT_URL", cls.qdrant_url),
        )


def project_root() -> Path:
    return Path.cwd()
