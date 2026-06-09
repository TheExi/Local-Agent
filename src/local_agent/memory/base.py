from __future__ import annotations

from abc import ABC, abstractmethod

from local_agent.models.memory import MemoryItem


class MemoryProvider(ABC):
    @abstractmethod
    def add(self, item: MemoryItem) -> MemoryItem:
        """Store a memory item and return it with its persisted id."""

    @abstractmethod
    def recall(self, query: str, limit: int = 6) -> list[MemoryItem]:
        """Return memories relevant to the query."""

    @abstractmethod
    def list_recent(self, limit: int = 20) -> list[MemoryItem]:
        """Return recent memories for inspection."""

