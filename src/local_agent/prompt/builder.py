from __future__ import annotations

from pathlib import Path

from local_agent.models.memory import MemoryItem


class PromptBuilder:
    def __init__(self, soul_path: Path | str):
        self.soul_path = Path(soul_path)

    def build(
        self,
        user_input: str,
        memories: list[MemoryItem],
        session_context: list[dict[str, str]] | None = None,
        tool_info: str | None = None,
        tool_result: dict | None = None,
        persona_info: str | None = None,
    ) -> str:
        soul = self._read_soul()
        memory_block = self._format_memories(memories)
        session_block = self._format_session_context(session_context or [])
        
        # Add persona info if provided
        persona_block = ""
        if persona_info:
            persona_block = f"\n\n## Persona\n{persona_info}"
        
        # Add tool info if provided
        tools_block = ""
        if tool_info:
            tools_block = f"\n\n## Available Tools\n{tool_info}"
        
        # Add tool result if provided
        result_block = ""
        if tool_result:
            result_block = f"\n\n## Tool Result\n{tool_result}"

        return (
            f"{soul.strip()}{persona_block}\n\n"
            "## Recent Conversation (Short-Term Memory)\n"
            f"{session_block}\n\n"
            "## Recalled Long-Term Memory\n"
            f"{memory_block}{tools_block}{result_block}\n\n"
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
        """格式化记忆 - 优化：长记忆自动摘要"""
        if not memories:
            return "- 暂无相关长期记忆。"
        
        MAX_CONTENT_LENGTH = 200  # 限制单条记忆最大长度
        
        lines = []
        for memory in memories:
            content = memory.content
            # 长记忆自动摘要
            if len(content) > MAX_CONTENT_LENGTH:
                content = content[:MAX_CONTENT_LENGTH] + "..."
            
            lines.append(f"- [{memory.kind.value}#{memory.id}] {content}")
        
        return "\n".join(lines)

    @staticmethod
    def _format_session_context(context: list[dict[str, str]]) -> str:
        if not context:
            return "- 暂无近期对话记录。"
        lines = []
        for msg in context[-6:]:  # Last 6 messages
            role = msg.get("role", "unknown")
            content = msg.get("content", "")
            lines.append(f"- {role}: {content}")
        return "\n".join(lines)

