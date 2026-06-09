from __future__ import annotations

from pathlib import Path

from local_agent.models.memory import MemoryItem


class PromptBuilder:
    def __init__(self, soul_path: Path | str):
        self.soul_path = Path(soul_path)

    def build(self, user_input: str, memories: list[MemoryItem]) -> str:
        soul = self._read_soul()
        memory_block = self._format_memories(memories)
        return (
            f"{soul.strip()}\n\n"
            "## Recalled Long-Term Memory\n"
            f"{memory_block}\n\n"
            "## Current User Input\n"
            f"{user_input.strip()}\n\n"
            "## Instructions\n"
            "基于稳定人格、相关记忆和当前输入，给出自然、连续、可执行的回复。"
        )

    def _read_soul(self) -> str:
        if not self.soul_path.exists():
            return "# SOUL\n你是一个本地运行的数字分身 Agent。"
        return self.soul_path.read_text(encoding="utf-8")

    @staticmethod
    def _format_memories(memories: list[MemoryItem]) -> str:
        if not memories:
            return "- 暂无相关长期记忆。"
        return "\n".join(
            f"- [{memory.kind.value}#{memory.id}] {memory.content}" for memory in memories
        )

