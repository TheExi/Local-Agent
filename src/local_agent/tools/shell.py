from __future__ import annotations

import asyncio
import subprocess
from typing import Any, Dict, Optional

from pydantic import BaseModel


class ShellCommand(BaseModel):
    """Shell 命令"""
    command: str
    cwd: str = "."
    timeout: int = 60
    env: Dict[str, str] = {}


class ShellResult(BaseModel):
    """Shell 执行结果"""
    success: bool
    stdout: str = ""
    stderr: str = ""
    return_code: int = 0
    error: str = ""


class ShellExecutor:
    """Shell 命令执行器"""

    def __init__(self, timeout: int = 60, allowed_paths: Optional[list] = None):
        self.timeout = timeout
        self.allowed_paths = allowed_paths or []
        self._running_tasks = {}

    async def execute(self, command: str, cwd: str = ".", timeout: int = None, 
                     env: Optional[Dict[str, str]] = None) -> ShellResult:
        """执行 Shell 命令"""
        effective_timeout = timeout or self.timeout
        
        # 安全检查
        if not self._is_command_allowed(command):
            return ShellResult(
                success=False,
                error="Command not allowed"
            )

        try:
            process = await asyncio.create_subprocess_shell(
                command,
                cwd=cwd,
                env=env,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=effective_timeout
            )

            return ShellResult(
                success=process.returncode == 0,
                stdout=stdout.decode("utf-8", errors="replace"),
                stderr=stderr.decode("utf-8", errors="replace"),
                return_code=process.returncode
            )
        except asyncio.TimeoutError:
            return ShellResult(
                success=False,
                error=f"Command timed out after {effective_timeout} seconds"
            )
        except Exception as e:
            return ShellResult(
                success=False,
                error=str(e)
            )

    def execute_sync(self, command: str, cwd: str = ".", timeout: int = None,
                    env: Optional[Dict[str, str]] = None) -> ShellResult:
        """同步执行 Shell 命令"""
        effective_timeout = timeout or self.timeout

        if not self._is_command_allowed(command):
            return ShellResult(
                success=False,
                error="Command not allowed"
            )

        try:
            result = subprocess.run(
                command,
                cwd=cwd,
                env=env,
                capture_output=True,
                timeout=effective_timeout,
                shell=True
            )

            return ShellResult(
                success=result.returncode == 0,
                stdout=result.stdout.decode("utf-8", errors="replace"),
                stderr=result.stderr.decode("utf-8", errors="replace"),
                return_code=result.returncode
            )
        except subprocess.TimeoutExpired:
            return ShellResult(
                success=False,
                error=f"Command timed out after {effective_timeout} seconds"
            )
        except Exception as e:
            return ShellResult(
                success=False,
                error=str(e)
            )

    def _is_command_allowed(self, command: str) -> bool:
        """检查命令是否允许执行（安全检查）"""
        # 禁止的命令
        forbidden_commands = [
            "rm", "del", "remove-item", "erase",
            "format", "mkfs",
            "shutdown", "reboot", "restart",
            "chmod", "chown", "takeown",
            "curl", "wget", "Invoke-WebRequest",
            "powershell", "cmd", "bash", "python", "python3"
        ]

        command_lower = command.lower().strip()
        
        for forbidden in forbidden_commands:
            if command_lower.startswith(forbidden):
                return False
        
        return True

    async def run_powershell(self, script: str, cwd: str = ".") -> ShellResult:
        """执行 PowerShell 脚本"""
        command = f'powershell.exe -Command "{script}"'
        return await self.execute(command, cwd=cwd)

    async def run_python(self, code: str, cwd: str = ".") -> ShellResult:
        """执行 Python 代码"""
        import tempfile
        import os
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write(code)
            temp_file = f.name
        
        try:
            result = await self.execute(f'python "{temp_file}"', cwd=cwd)
        finally:
            os.unlink(temp_file)
        
        return result