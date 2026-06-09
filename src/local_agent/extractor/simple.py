from __future__ import annotations

import re

from local_agent.extractor.base import MemoryExtractor
from local_agent.models.memory import MemoryItem, MemoryKind


class SimpleMemoryExtractor(MemoryExtractor):
    remember_pattern = re.compile(r"记住[：:，, ]?(.+)")
    preference_pattern = re.compile(r"(我(?:喜欢|偏好|更想|希望|习惯).+)")

    def extract(self, user_input: str, assistant_reply: str) -> list[MemoryItem]:
        del assistant_reply
        text = user_input.strip()
        if not text:
            return []

        memories: list[MemoryItem] = []
        remember_match = self.remember_pattern.search(text)
        if remember_match:
            memories.append(
                MemoryItem(
                    kind=MemoryKind.PREFERENCE,
                    content=remember_match.group(1).strip(),
                    importance=0.8,
                    metadata={"source": "simple_extractor"},
                )
            )
            return memories

        preference_match = self.preference_pattern.search(text)
        if preference_match:
            memories.append(
                MemoryItem(
                    kind=MemoryKind.PREFERENCE,
                    content=preference_match.group(1).strip(),
                    importance=0.8,
                    metadata={"source": "simple_extractor"},
                )
            )

        if "我是" in text or "我的" in text:
            memories.append(
                MemoryItem(
                    kind=MemoryKind.SEMANTIC,
                    content=text,
                    importance=0.6,
                    metadata={"source": "simple_extractor"},
                )
            )

        return self._dedupe(memories)

    @staticmethod
    def _dedupe(memories: list[MemoryItem]) -> list[MemoryItem]:
        seen: set[str] = set()
        unique: list[MemoryItem] = []
        for memory in memories:
            if memory.content not in seen:
                unique.append(memory)
                seen.add(memory.content)
        return unique
