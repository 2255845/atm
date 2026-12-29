"""A stand-in for Claude. It returns prepared text and never contacts, starts or executes anything."""
from .model import SIMULATED, Task


class ClaudeSimulator:
    name = "claude-simulator"

    def run(self, task: Task) -> str:
        """The same title and description always give the same text."""
        return (f"{SIMULATED}\n"
                f"Симулятор Claude обработал задачу «{task.title}».\n"
                f"Длина описания: {len(task.description)} симв.\n"
                "Это заранее заданный тестовый текст. Настоящий агент не запускался, работа по задаче не выполнялась.")
