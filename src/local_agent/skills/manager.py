from __future__ import annotations

import json
from pathlib import Path
from typing import Any, List

from pydantic import BaseModel

from .parser import SkillParser


class Skill(BaseModel):
    name: str
    description: str
    enabled: bool = True
    path: str | None = None
    tags: List[str] = []


class SkillManager:
    """管理基于 Markdown 的技能系统（标准 SKILL.md 格式）"""

    def __init__(self, skills_dir: str = "skills"):
        self.skills_dir = Path(skills_dir)
        self.skills_dir.mkdir(exist_ok=True)
        self.skills: dict[str, Skill] = {}
        self.parser = SkillParser()
        
        # 技能状态持久化文件
        self.state_file = Path(".skills_state.json")
        self._enabled_skills: dict[str, bool] = {}
        
        self._load_skills()
        self._load_state()

    def _load_state(self):
        """从文件加载技能启用状态"""
        if self.state_file.exists():
            try:
                with open(self.state_file, "r", encoding="utf-8") as f:
                    self._enabled_skills = json.load(f)
            except Exception:
                self._enabled_skills = {}
        
        # 应用保存的状态到技能
        for name, enabled in self._enabled_skills.items():
            if name in self.skills:
                self.skills[name].enabled = enabled

    def _save_state(self):
        """保存技能启用状态到文件"""
        try:
            with open(self.state_file, "w", encoding="utf-8") as f:
                json.dump(self._enabled_skills, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"Failed to save skill state: {e}")

    def _load_skills(self):
        """加载所有技能文件"""
        for skill_file in self.skills_dir.glob("*.md"):
            skill = self._load_skill_from_file(skill_file)
            if skill:
                self.skills[skill.name] = skill

    def _load_skill_from_file(self, filepath: Path) -> Skill | None:
        """从标准 SKILL.md 文件加载技能"""
        try:
            parsed_skill = self.parser.parse_file(filepath)
            
            return Skill(
                name=parsed_skill.name,
                description=parsed_skill.description,
                enabled=True,
                path=str(filepath),
                tags=parsed_skill.tags,
            )
        except Exception:
            return None

    def get_skills(self) -> List[Skill]:
        """获取所有技能"""
        return list(self.skills.values())

    def get_skill(self, name: str) -> Skill | None:
        """获取单个技能"""
        return self.skills.get(name)

    def add_skill(self, name: str, content: str, description: str = "", tags: List[str] = []):
        """添加新技能（标准 SKILL.md 格式）"""
        filepath = self.skills_dir / f"{name}.md"
        if filepath.exists():
            raise ValueError(f"Skill '{name}' already exists")
        
        # 创建标准 SKILL.md 格式文件
        frontmatter = f"---\nname: {name}\n"
        if description:
            frontmatter += f"description: {description}\n"
        if tags:
            frontmatter += f"tags: {', '.join(tags)}\n"
        frontmatter += "---\n\n"
        
        skill_content = frontmatter + content
        
        filepath.write_text(skill_content, encoding="utf-8")
        
        skill = Skill(
            name=name,
            description=description,
            enabled=True,
            path=str(filepath),
            tags=tags,
        )
        self.skills[name] = skill
        return skill

    def update_skill(self, name: str, **kwargs):
        """更新技能"""
        if name not in self.skills:
            raise ValueError(f"Skill '{name}' not found")
        
        skill = self.skills[name]
        
        if "enabled" in kwargs:
            skill.enabled = kwargs["enabled"]
        
        if "description" in kwargs:
            skill.description = kwargs["description"]
        
        if "tags" in kwargs:
            skill.tags = kwargs["tags"]
        
        if skill.path:
            filepath = Path(skill.path)
            if filepath.exists():
                content = filepath.read_text(encoding="utf-8")
                if "description" in kwargs or "tags" in kwargs:
                    content = self._update_frontmatter(content, kwargs)
                filepath.write_text(content, encoding="utf-8")
        
        return skill

    def _update_frontmatter(self, content: str, updates: dict) -> str:
        """更新 YAML frontmatter"""
        if not content.startswith("---\n"):
            return content
        
        end_idx = content.find("\n---\n", 4)
        if end_idx == -1:
            return content
        
        frontmatter_content = content[4:end_idx]
        body = content[end_idx + 5:]
        
        lines = frontmatter_content.split("\n")
        new_lines = []
        
        for line in lines:
            line = line.strip()
            if not line:
                new_lines.append("")
                continue
            
            if ":" in line:
                idx = line.index(":")
                key = line[:idx].strip()
                
                if key == "description" and "description" in updates:
                    new_lines.append(f"description: {updates['description']}")
                elif key == "tags" and "tags" in updates:
                    new_lines.append(f"tags: {', '.join(updates['tags'])}")
                else:
                    new_lines.append(line)
            else:
                new_lines.append(line)
        
        new_frontmatter = "---\n" + "\n".join(new_lines) + "\n---\n"
        return new_frontmatter + body

    def delete_skill(self, name: str) -> bool:
        """删除技能"""
        if name not in self.skills:
            return False
        
        skill = self.skills[name]
        if skill.path:
            filepath = Path(skill.path)
            if filepath.exists():
                filepath.unlink()
        
        del self.skills[name]
        return True

    def enable_skill(self, name: str) -> bool:
        """启用技能"""
        if name in self.skills:
            self.skills[name].enabled = True
            self._enabled_skills[name] = True
            self._save_state()  # 持久化状态
            return True
        return False

    def disable_skill(self, name: str) -> bool:
        """禁用技能"""
        if name in self.skills:
            self.skills[name].enabled = False
            self._enabled_skills[name] = False
            self._save_state()  # 持久化状态
            return True
        return False

    def get_enabled_skills(self) -> List[Skill]:
        """获取所有启用的技能"""
        return [s for s in self.skills.values() if s.enabled]

    def reload_skills(self):
        """重新加载所有技能"""
        self.skills.clear()
        self._load_skills()