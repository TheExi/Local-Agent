from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class WorkspaceFile(BaseModel):
    """工作空间文件"""
    path: str
    name: str
    size: int
    modified_at: str
    is_directory: bool


class WorkspaceState(BaseModel):
    """工作空间状态"""
    name: str
    path: str
    files: List[WorkspaceFile] = []
    git_status: str = ""
    last_activity: str = ""


class WorkspaceManager:
    """持久化工作空间管理器"""

    def __init__(self, base_path: str = "workspace"):
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)
        self.logs_path = self.base_path / "logs"
        self.logs_path.mkdir(exist_ok=True)
        
        self._current_workspace = "default"
        self._ensure_workspace("default")

    def _ensure_workspace(self, name: str):
        """确保工作空间目录存在"""
        workspace_path = self.base_path / name
        workspace_path.mkdir(exist_ok=True)
        
        # 创建必要的子目录
        (workspace_path / "files").mkdir(exist_ok=True)
        (workspace_path / "scripts").mkdir(exist_ok=True)
        (workspace_path / "output").mkdir(exist_ok=True)

    def set_workspace(self, name: str):
        """切换工作空间"""
        self._ensure_workspace(name)
        self._current_workspace = name

    def get_current_workspace(self) -> str:
        """获取当前工作空间名称"""
        return self._current_workspace

    def get_workspace_path(self) -> Path:
        """获取当前工作空间路径"""
        return self.base_path / self._current_workspace

    def list_workspaces(self) -> List[str]:
        """列出所有工作空间"""
        workspaces = []
        for item in self.base_path.iterdir():
            if item.is_dir():
                workspaces.append(item.name)
        return workspaces

    def create_workspace(self, name: str) -> bool:
        """创建新工作空间"""
        try:
            self._ensure_workspace(name)
            return True
        except Exception:
            return False

    def delete_workspace(self, name: str) -> bool:
        """删除工作空间"""
        if name == "default":
            return False
        
        try:
            shutil.rmtree(self.base_path / name)
            if self._current_workspace == name:
                self._current_workspace = "default"
            return True
        except Exception:
            return False

    def list_files(self, directory: str = "files") -> List[WorkspaceFile]:
        """列出目录中的文件"""
        files = []
        target_path = self.get_workspace_path() / directory
        
        if not target_path.exists():
            return files
        
        for item in target_path.iterdir():
            stat = item.stat()
            files.append(WorkspaceFile(
                path=str(item.relative_to(self.get_workspace_path())),
                name=item.name,
                size=stat.st_size,
                modified_at=datetime.fromtimestamp(stat.st_mtime).isoformat(),
                is_directory=item.is_dir()
            ))
        
        return files

    def read_file(self, filepath: str) -> Optional[str]:
        """读取文件内容"""
        try:
            full_path = self.get_workspace_path() / filepath
            return full_path.read_text(encoding="utf-8")
        except Exception:
            return None

    def write_file(self, filepath: str, content: str) -> bool:
        """写入文件"""
        try:
            full_path = self.get_workspace_path() / filepath
            full_path.parent.mkdir(parents=True, exist_ok=True)
            full_path.write_text(content, encoding="utf-8")
            self._log_activity(f"write_file: {filepath}")
            return True
        except Exception:
            return False

    def delete_file(self, filepath: str) -> bool:
        """删除文件"""
        try:
            full_path = self.get_workspace_path() / filepath
            if full_path.is_file():
                full_path.unlink()
                self._log_activity(f"delete_file: {filepath}")
                return True
            elif full_path.is_dir():
                shutil.rmtree(full_path)
                self._log_activity(f"delete_dir: {filepath}")
                return True
            return False
        except Exception:
            return False

    async def run_command(self, command: str) -> Dict[str, Any]:
        """在工作空间中运行命令"""
        cwd = self.get_workspace_path() / "scripts"
        cwd.mkdir(exist_ok=True)
        
        self._log_activity(f"run_command: {command}")
        
        try:
            process = await asyncio.create_subprocess_shell(
                command,
                cwd=cwd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=120
            )

            return {
                "success": process.returncode == 0,
                "stdout": stdout.decode("utf-8", errors="replace"),
                "stderr": stderr.decode("utf-8", errors="replace"),
                "return_code": process.returncode
            }
        except asyncio.TimeoutError:
            return {
                "success": False,
                "stdout": "",
                "stderr": "Command timed out",
                "return_code": -1
            }
        except Exception as e:
            return {
                "success": False,
                "stdout": "",
                "stderr": str(e),
                "return_code": -1
            }

    def get_git_status(self) -> str:
        """获取 Git 状态"""
        workspace_path = self.get_workspace_path()
        
        try:
            result = subprocess.run(
                ["git", "status"],
                cwd=workspace_path,
                capture_output=True,
                text=True
            )
            return result.stdout or result.stderr
        except Exception:
            return "Not a git repository"

    def init_git(self) -> bool:
        """初始化 Git 仓库"""
        workspace_path = self.get_workspace_path()
        
        try:
            subprocess.run(["git", "init"], cwd=workspace_path, capture_output=True)
            subprocess.run(["git", "config", "user.email", "agent@local"], cwd=workspace_path, capture_output=True)
            subprocess.run(["git", "config", "user.name", "Local Agent"], cwd=workspace_path, capture_output=True)
            self._log_activity("git_init")
            return True
        except Exception:
            return False

    async def git_commit(self, message: str = "Auto commit") -> bool:
        """提交更改"""
        workspace_path = self.get_workspace_path()
        
        try:
            subprocess.run(["git", "add", "."], cwd=workspace_path, capture_output=True)
            result = subprocess.run(
                ["git", "commit", "-m", message],
                cwd=workspace_path,
                capture_output=True,
                text=True
            )
            self._log_activity(f"git_commit: {message}")
            return result.returncode == 0
        except Exception:
            return False

    def get_logs(self, limit: int = 100) -> List[str]:
        """获取日志"""
        logs = []
        log_file = self.logs_path / f"{self._current_workspace}.log"
        
        if log_file.exists():
            lines = log_file.read_text(encoding="utf-8").split("\n")
            logs = lines[-limit:]
        
        return logs

    def _log_activity(self, action: str):
        """记录活动日志"""
        log_file = self.logs_path / f"{self._current_workspace}.log"
        timestamp = datetime.now().isoformat()
        log_line = f"{timestamp} - {action}\n"
        
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(log_line)

    def get_state(self) -> WorkspaceState:
        """获取工作空间状态"""
        return WorkspaceState(
            name=self._current_workspace,
            path=str(self.get_workspace_path()),
            files=self.list_files(),
            git_status=self.get_git_status(),
            last_activity=datetime.now().isoformat()
        )

    def backup_workspace(self) -> str:
        """备份工作空间"""
        backup_name = f"{self._current_workspace}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        backup_path = self.base_path.parent / "backups" / backup_name
        
        try:
            shutil.copytree(self.get_workspace_path(), backup_path)
            self._log_activity(f"backup: {backup_name}")
            return str(backup_path)
        except Exception:
            return ""