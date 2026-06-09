from __future__ import annotations

from abc import ABC, abstractmethod


class SkillProvider(ABC):
    @abstractmethod
    def list_skills(self) -> list[str]:
        """Return available skill names."""

