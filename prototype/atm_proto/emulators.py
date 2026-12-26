"""Deterministic stand-ins for the agents. They only return a prepared outcome and never contact a real agent."""
from .models import EmulatorResult, Role, Task


class Emulator:
    role: Role

    def __init__(self, succeed: bool = True) -> None:
        self.succeed = succeed

    def run(self, task: Task) -> EmulatorResult:
        outcome = "success" if self.succeed else "failure"
        return EmulatorResult(self.succeed, f"[EMULATED {self.role.value}] {outcome}: {task.title}")


class ClaudeEmulator(Emulator):
    role = Role.CLAUDE


class CodexEmulator(Emulator):
    role = Role.CODEX
