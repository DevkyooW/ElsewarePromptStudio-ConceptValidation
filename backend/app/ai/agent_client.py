"""Elseware Prompt Studio - Agent Tool Client

Calls agent tools (Claude Code, mimo code, Hermes code) via subprocess.
Used for complex multi-step tasks that require tool use.
"""

import asyncio
from typing import Optional
from ..core.config import settings


class AgentClient:
    """Client for agent tools via subprocess."""

    # Supported agent tools and their CLI commands
    TOOL_COMMANDS = {
        "claude-code": "claude",
        "mimo-code": "mimo",
        "hermes-code": "hermes",
    }

    async def run(
        self,
        prompt: str,
        tool: str = "claude-code",
        timeout: int = 300,
        working_dir: Optional[str] = None,
    ) -> str:
        """Run an agent tool with the given prompt.

        Args:
            prompt: The task prompt for the agent
            tool: Agent tool to use (claude-code / mimo-code / hermes-code)
            timeout: Maximum execution time in seconds
            working_dir: Working directory for the agent

        Returns:
            The agent's output as a string
        """
        command = self.TOOL_COMMANDS.get(tool)
        if not command:
            raise ValueError(f"Unsupported agent tool: {tool}. Supported: {list(self.TOOL_COMMANDS.keys())}")

        # Build command
        cmd = [command, "-p", prompt, "--output-format", "text"]

        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=working_dir,
            )

            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=timeout,
                )
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
                raise TimeoutError(f"Agent tool '{tool}' timed out after {timeout}s")

            if process.returncode != 0:
                error_msg = stderr.decode().strip()
                raise RuntimeError(f"Agent tool '{tool}' failed (exit {process.returncode}): {error_msg}")

            return stdout.decode().strip()

        except FileNotFoundError:
            raise RuntimeError(
                f"Agent tool '{tool}' not found. "
                f"Make sure '{command}' is installed and in PATH."
            )

    async def run_with_streaming(
        self,
        prompt: str,
        tool: str = "claude-code",
        timeout: int = 300,
        working_dir: Optional[str] = None,
    ):
        """Run an agent tool with streaming output.

        Yields output chunks as they become available.
        """
        command = self.TOOL_COMMANDS.get(tool)
        if not command:
            raise ValueError(f"Unsupported agent tool: {tool}")

        cmd = [command, "-p", prompt, "--output-format", "stream-json"]

        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=working_dir,
        )

        try:
            async def read_output():
                while True:
                    line = await process.stdout.readline()
                    if not line:
                        break
                    yield line.decode().strip()

            async for line in read_output():
                if line:
                    yield line

        except asyncio.TimeoutError:
            process.kill()
            await process.wait()
            raise TimeoutError(f"Agent tool '{tool}' timed out after {timeout}s")

        finally:
            if process.returncode is None:
                process.terminate()
                await process.wait()

    def is_tool_available(self, tool: str) -> bool:
        """Check if an agent tool is available."""
        import shutil
        command = self.TOOL_COMMANDS.get(tool)
        if not command:
            return False
        return shutil.which(command) is not None

    def get_available_tools(self) -> list[str]:
        """List available agent tools."""
        return [tool for tool in self.TOOL_COMMANDS if self.is_tool_available(tool)]
