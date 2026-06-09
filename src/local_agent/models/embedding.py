from __future__ import annotations

from abc import ABC, abstractmethod


class EmbeddingProvider(ABC):
    @abstractmethod
    def embed(self, text: str) -> list[float] | None:
        """Return an embedding vector for text, or None when disabled/unavailable."""


class NullEmbeddingProvider(EmbeddingProvider):
    def embed(self, text: str) -> list[float] | None:
        del text
        return None
