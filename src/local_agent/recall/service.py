from __future__ import annotations

from local_agent.memory.base import MemoryProvider
from local_agent.models.memory import MemoryItem


class RecallService:
    def __init__(self, memory: MemoryProvider, limit: int = 6):
        self.memory = memory
        self.limit = limit

    def recall(self, user_input: str) -> list[MemoryItem]:
        return self.memory.recall(user_input, limit=self.limit)

