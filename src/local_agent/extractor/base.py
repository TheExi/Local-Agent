from __future__ import annotations

from abc import ABC, abstractmethod

from local_agent.models.memory import MemoryItem


class MemoryExtractor(ABC):
    @abstractmethod
    def extract(self, user_input: str, assistant_reply: str) -> list[MemoryItem]:
        """Extract durable memories from a completed turn."""

