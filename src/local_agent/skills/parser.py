from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Pattern, Tuple


@dataclass
class SkillParameter:
    name: str
    type: str = "str"
    required: bool = True
    default: Any = None
    description: str = ""


@dataclass
class SkillAction:
    type: str
    content: str
    parameters: Dict[str, Any] = None


@dataclass
class SkillMemory:
    type: str
    key: str
    value: str = ""
    condition: str = ""


@dataclass
class ParsedSkill:
    name: str
    description: str
    tags: List[str] = None
    parameters: List[SkillParameter] = None
    actions: List[SkillAction] = None
    memory: List[SkillMemory] = None
    examples: List[str] = None
    body: str = ""

    def __post_init__(self):
        if self.tags is None:
            self.tags = []
        if self.parameters is None:
            self.parameters = []
        if self.actions is None:
            self.actions = []
        if self.memory is None:
            self.memory = []
        if self.examples is None:
            self.examples = []


class SkillParser:
    """解析标准 SKILL.md 格式（YAML frontmatter + Markdown）"""

    def __init__(self):
        self.section_patterns = {
            "description": re.compile(r"^#{1,2}\s*[Dd]escription"),
            "parameters": re.compile(r"^#{1,2}\s*[Pp]arameters"),
            "actions": re.compile(r"^#{1,2}\s*[Aa]ctions"),
            "memory": re.compile(r"^#{1,2}\s*[Mm]emory"),
            "examples": re.compile(r"^#{1,2}\s*[Ee]xamples"),
            "tags": re.compile(r"^#{1,2}\s*[Tt]ags"),
            "steps": re.compile(r"^#{1,2}\s*[Ss]teps"),
        }

    def parse(self, content: str, filename: str = "") -> ParsedSkill:
        """解析技能内容"""
        # 首先尝试解析 YAML frontmatter
        frontmatter, body = self._extract_frontmatter(content)
        
        # 从 frontmatter 获取元数据
        name = frontmatter.get("name", Path(filename).stem if filename else "untitled")
        description = frontmatter.get("description", "")
        tags = frontmatter.get("tags", [])
        
        # 如果 tags 是字符串，按逗号分割
        if isinstance(tags, str):
            tags = [t.strip() for t in tags.split(",") if t.strip()]
        
        skill = ParsedSkill(
            name=name,
            description=description,
            tags=tags,
            body=body
        )
        
        lines = body.split("\n")
        current_section = None
        in_code_block = False
        
        for line in lines:
            if line.startswith("```"):
                in_code_block = not in_code_block
                continue
            
            if in_code_block and current_section != "actions":
                continue
            
            detected_section = self._detect_section(line)
            if detected_section:
                current_section = detected_section
                continue
            
            if current_section:
                self._parse_section_content(skill, current_section, line)
            elif line.startswith("# ") and not skill.name:
                skill.name = line[2:].strip()
        
        # 如果 frontmatter 没有 description，从正文提取
        if not skill.description:
            skill.description = self._extract_description_from_body(body)
        
        return skill

    def _extract_frontmatter(self, content: str) -> Tuple[Dict[str, Any], str]:
        """提取 YAML frontmatter"""
        frontmatter = {}
        body = content
        
        if content.startswith("---\n"):
            end_idx = content.find("\n---\n", 4)
            if end_idx != -1:
                frontmatter_content = content[4:end_idx]
                body = content[end_idx + 5:]
                frontmatter = self._parse_yaml_frontmatter(frontmatter_content)
        
        return frontmatter, body

    def _parse_yaml_frontmatter(self, content: str) -> Dict[str, Any]:
        """解析 YAML frontmatter（简化版）"""
        result = {}
        lines = content.split("\n")
        
        for line in lines:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            
            if ":" in line:
                idx = line.index(":")
                key = line[:idx].strip()
                value = line[idx + 1:].strip()
                
                # 尝试解析值
                if value.lower() == "true":
                    result[key] = True
                elif value.lower() == "false":
                    result[key] = False
                elif value.isdigit():
                    result[key] = int(value)
                elif value.startswith("[") and value.endswith("]"):
                    result[key] = [v.strip() for v in value[1:-1].split(",")]
                else:
                    result[key] = value
        
        return result

    def _extract_description_from_body(self, body: str) -> str:
        """从正文提取描述"""
        lines = body.split("\n")
        description = ""
        
        for line in lines:
            line = line.strip()
            if line.startswith("#") or line.startswith("-") or line.startswith("*"):
                break
            if line:
                description += line + " "
        
        return description.strip()

    def _detect_section(self, line: str) -> Optional[str]:
        """检测章节"""
        for section, pattern in self.section_patterns.items():
            if pattern.match(line):
                return section
        return None

    def _parse_section_content(self, skill: ParsedSkill, section: str, line: str):
        """解析章节内容"""
        line = line.strip()
        
        if not line:
            return
        
        if section == "description":
            if skill.description:
                skill.description += " " + line
            else:
                skill.description = line
        
        elif section == "tags":
            new_tags = [t.strip() for t in line.split(",") if t.strip()]
            skill.tags.extend(new_tags)
        
        elif section == "parameters":
            param = self._parse_parameter(line)
            if param:
                skill.parameters.append(param)
        
        elif section == "actions" or section == "steps":
            action = self._parse_action(line)
            if action:
                skill.actions.append(action)
        
        elif section == "memory":
            memory = self._parse_memory(line)
            if memory:
                skill.memory.append(memory)
        
        elif section == "examples":
            skill.examples.append(line)

    def _parse_parameter(self, line: str) -> Optional[SkillParameter]:
        """解析参数定义"""
        if line.startswith("- "):
            line = line[2:]
        
        match = re.match(r"(\w+)\s*:\s*(\w+)", line)
        if not match:
            return None
        
        name = match.group(1)
        param_type = match.group(2)
        rest = line[match.end():]
        
        required = True
        default = None
        description = ""
        
        default_match = re.search(r"=\s*([^\s]+)", rest)
        if default_match:
            required = False
            default = default_match.group(1)
            rest = rest[:default_match.start()] + rest[default_match.end():]
        
        if "[required]" in rest:
            required = True
            rest = rest.replace("[required]", "")
        elif "[optional]" in rest:
            required = False
            rest = rest.replace("[optional]", "")
        
        desc_match = re.search(r"- (.*)", rest)
        if desc_match:
            description = desc_match.group(1).strip()
        
        return SkillParameter(
            name=name,
            type=param_type,
            required=required,
            default=default,
            description=description
        )

    def _parse_action(self, line: str) -> Optional[SkillAction]:
        """解析动作定义"""
        if not line:
            return None
        
        action_types = ["say", "ask", "call", "set", "if", "while", "end"]
        for action_type in action_types:
            if line.startswith(action_type + ":"):
                content = line[len(action_type) + 1:].strip()
                params = self._parse_action_parameters(content)
                return SkillAction(type=action_type, content=content, parameters=params)
        
        return SkillAction(type="say", content=line)

    def _parse_action_parameters(self, content: str) -> Dict[str, Any]:
        """解析动作参数"""
        params = {}
        matches = re.findall(r"\{(\w+)=([^}]+)\}", content)
        for key, value in matches:
            params[key.strip()] = value.strip()
        return params

    def _parse_memory(self, line: str) -> Optional[SkillMemory]:
        """解析记忆操作"""
        parts = line.split()
        if len(parts) < 2:
            return None
        
        mem_type = parts[0]
        key = parts[1]
        value = ""
        condition = ""
        
        rest = " ".join(parts[2:])
        if "=" in rest:
            idx = rest.index("=")
            value = rest[idx + 1:].strip()
            rest = rest[:idx].strip()
        
        if "if" in rest:
            condition = rest[rest.index("if") + 2:].strip()
        
        return SkillMemory(type=mem_type, key=key, value=value, condition=condition)

    def parse_file(self, filepath: Path) -> ParsedSkill:
        """从文件解析技能"""
        content = filepath.read_text(encoding="utf-8")
        return self.parse(content, str(filepath))