from __future__ import annotations

from abc import ABC, abstractmethod


class VectorProvider(ABC):
    @abstractmethod
    def embed(self, text: str) -> list[float] | None:
        """Generate embedding vector for text."""

    @abstractmethod
    def embed_batch(self, texts: list[str]) -> list[list[float]] | None:
        """Generate embedding vectors for multiple texts."""
