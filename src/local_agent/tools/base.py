from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class ToolProvider(ABC):
    @abstractmethod
    async def call(self, name: str, arguments: dict[str, Any]) -> Any:
        """Call a tool by name."""

