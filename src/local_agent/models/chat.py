from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: str
    content: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"


class AgentReply(BaseModel):
    reply: str
    recalled_memory_ids: list[int] = Field(default_factory=list)
    stored_memory_ids: list[int] = Field(default_factory=list)
    session_id: str = "default"


class ChatTurn(BaseModel):
    user: ChatMessage
    assistant: ChatMessage
    session_id: str = "default"

