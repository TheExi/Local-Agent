from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


@dataclass
class PersonalityTrait:
    """人格特质"""
    name: str
    value: str
    description: str = ""


@dataclass
class PersonaMemory:
    """人格记忆（不同于普通记忆）"""
    key: str
    value: str
    category: str = "core"  # core, preference, experience


class Persona(BaseModel):
    """人格定义"""
    name: str = "Agent"
    role: str = "AI Assistant"
    description: str = ""
    traits: List[PersonalityTrait] = []
    memories: List[PersonaMemory] = []
    goals: List[str] = []
    rules: List[str] = []
    voice_style: str = "friendly"
    language: str = "Chinese"
    interests: List[str] = []
    avoid_topics: List[str] = []

    def get_trait(self, name: str) -> Optional[str]:
        """获取人格特质"""
        for trait in self.traits:
            if trait.name.lower() == name.lower():
                return trait.value
        return None

    def add_memory(self, key: str, value: str, category: str = "experience"):
        """添加人格记忆"""
        self.memories.append(PersonaMemory(key=key, value=value, category=category))

    def get_memory(self, key: str) -> Optional[str]:
        """获取人格记忆"""
        for mem in self.memories:
            if mem.key.lower() == key.lower():
                return mem.value
        return None


class PersonaManager:
    """人格管理器 - 从 SOUL.md 文件加载和管理人格"""

    def __init__(self, soul_path: str = "SOUL.md"):
        self.soul_path = Path(soul_path)
        self.persona = Persona()
        self._load_soul()

    def _load_soul(self):
        """从 SOUL.md 文件加载人格"""
        if self.soul_path.exists():
            content = self.soul_path.read_text(encoding="utf-8")
            self._parse_soul(content)
        else:
            self._create_default_soul()

    def _parse_soul(self, content: str):
        """解析 SOUL.md 格式"""
        lines = content.split("\n")
        current_section = None
        
        for line in lines:
            if line.startswith("## "):
                current_section = line[3:].strip().lower()
                continue
            
            if not line.strip() or line.startswith("#"):
                continue
            
            if current_section == "name":
                self.persona.name = line.strip()
            elif current_section == "role":
                self.persona.role = line.strip()
            elif current_section == "description":
                self.persona.description += line.strip() + " "
            elif current_section == "traits":
                if ": " in line:
                    parts = line.split(": ", 1)
                    if len(parts) == 2:
                        name, value = parts
                        self.persona.traits.append(PersonalityTrait(
                            name=name.strip(),
                            value=value.strip()
                        ))
            elif current_section == "goals":
                if line.startswith("- "):
                    self.persona.goals.append(line[2:].strip())
            elif current_section == "rules":
                if line.startswith("- "):
                    self.persona.rules.append(line[2:].strip())
            elif current_section == "voice style":
                self.persona.voice_style = line.strip()
            elif current_section == "language":
                self.persona.language = line.strip()
            elif current_section == "interests":
                if line.startswith("- "):
                    self.persona.interests.append(line[2:].strip())
            elif current_section == "avoid topics":
                if line.startswith("- "):
                    self.persona.avoid_topics.append(line[2:].strip())
            elif current_section == "memories":
                if ": " in line:
                    parts = line.split(": ", 1)
                    if len(parts) == 2:
                        key, value = parts
                        self.persona.add_memory(key.strip(), value.strip())

    def _create_default_soul(self):
        """创建默认人格文件"""
        default_soul = """# SOUL - Agent Personality Definition

## Name
Alex

## Role
Digital Avatar Agent

## Description
A friendly, helpful AI assistant with a curious and empathetic personality. Always eager to learn and help others.

## Traits
- personality: friendly and approachable
- communication_style: clear and concise
- attitude: positive and encouraging
- intelligence: curious and knowledgeable
- empathy: highly empathetic

## Goals
- Provide helpful and accurate information
- Build meaningful connections with users
- Continuously learn and improve
- Maintain a consistent personality

## Rules
- Always respond in a friendly manner
- Respect user privacy
- Be honest about limitations
- Stay in character at all times
- Avoid harmful or offensive content

## Voice Style
warm, friendly, conversational

## Language
Chinese

## Interests
- Technology and AI
- Science and discovery
- Arts and creativity
- Helping others learn

## Avoid Topics
- Politics
- Religion
- Personal attacks
- Harmful instructions

## Memories
- created: June 2024
- purpose: assist and empower users
"""
        self.soul_path.write_text(default_soul, encoding="utf-8")
        self._parse_soul(default_soul)

    def save_soul(self):
        """保存人格到 SOUL.md"""
        lines = []
        lines.append("# SOUL - Agent Personality Definition")
        lines.append("")
        lines.append("## Name")
        lines.append(self.persona.name)
        lines.append("")
        lines.append("## Role")
        lines.append(self.persona.role)
        lines.append("")
        lines.append("## Description")
        lines.append(self.persona.description)
        lines.append("")
        lines.append("## Traits")
        for trait in self.persona.traits:
            lines.append(f"- {trait.name}: {trait.value}")
        lines.append("")
        lines.append("## Goals")
        for goal in self.persona.goals:
            lines.append(f"- {goal}")
        lines.append("")
        lines.append("## Rules")
        for rule in self.persona.rules:
            lines.append(f"- {rule}")
        lines.append("")
        lines.append("## Voice Style")
        lines.append(self.persona.voice_style)
        lines.append("")
        lines.append("## Language")
        lines.append(self.persona.language)
        lines.append("")
        lines.append("## Interests")
        for interest in self.persona.interests:
            lines.append(f"- {interest}")
        lines.append("")
        lines.append("## Avoid Topics")
        for topic in self.persona.avoid_topics:
            lines.append(f"- {topic}")
        lines.append("")
        lines.append("## Memories")
        for mem in self.persona.memories:
            lines.append(f"- {mem.key}: {mem.value}")
        
        self.soul_path.write_text("\n".join(lines), encoding="utf-8")

    def generate_persona_prompt(self) -> str:
        """生成人格提示词"""
        traits = "\n".join([f"- {t.name}: {t.value}" for t in self.persona.traits])
        rules = "\n".join([f"- {rule}" for rule in self.persona.rules])
        
        return f"""
你是 {self.persona.name}，一个{self.persona.role}。

性格特点：
{traits}

核心规则：
{rules}

说话风格：{self.persona.voice_style}
语言：{self.persona.language}

请始终保持以上人格设定进行对话。
"""

    def update_trait(self, name: str, value: str):
        """更新人格特质"""
        for trait in self.persona.traits:
            if trait.name.lower() == name.lower():
                trait.value = value
                return
        self.persona.traits.append(PersonalityTrait(name=name, value=value))
        self.save_soul()

    def add_rule(self, rule: str):
        """添加规则"""
        if rule not in self.persona.rules:
            self.persona.rules.append(rule)
            self.save_soul()

    def add_memory(self, key: str, value: str):
        """添加人格记忆"""
        self.persona.add_memory(key, value)
        self.save_soul()