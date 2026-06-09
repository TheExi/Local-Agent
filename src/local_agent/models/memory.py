from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum

from pydantic import BaseModel, Field


class MemoryKind(StrEnum):
    SEMANTIC = "semantic"
    EPISODIC = "episodic"
    PREFERENCE = "preference"
    SKILL = "skill"


class MemoryItem(BaseModel):
    content: str
    kind: MemoryKind = MemoryKind.SEMANTIC
    importance: float = 0.5
    metadata: dict[str, str] = Field(default_factory=dict)
    id: int | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

