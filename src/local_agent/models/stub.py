from __future__ import annotations

from local_agent.models.llm import LLMProvider


class StubLLMProvider(LLMProvider):
    async def generate(self, prompt: str) -> str:
        current_input = prompt.split("## Current User Input", maxsplit=1)[-1]
        current_input = current_input.split("## Instructions", maxsplit=1)[0].strip()
        return (
            "已收到你的指令。当前是本地 UI 试水模式，还没有接入真实 Qwen。"
            f"\n\n你刚才说：{current_input}"
        )

