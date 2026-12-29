"""What the user can do with a task. Each action runs only when it is called; nothing is queued or repeated."""
from .model import SIMULATED, Status, Task
from .simulator import ClaudeSimulator
from .store import Store


class Service:
    def __init__(self, store: Store, simulator: ClaudeSimulator | None = None) -> None:
        self.store = store
        self._simulator = simulator or ClaudeSimulator()

    def assign(self, task_id: int) -> Task:
        return self.store.change(task_id, Status.ASSIGNED, "Назначена симулятору Claude. Симуляция не запущена",
                                 assignee=self._simulator.name)

    def simulate(self, task_id: int) -> Task:
        """Run the simulator once, in this call. A simulator error gives a failed task, never a completed one.

        The start and the outcome are separate operations. If the outcome cannot be saved, the error is raised with
        a note, and store.recent tells what is known about each of the two.
        """
        task = self.store.change(task_id, Status.RUNNING, "Пользователь запустил симуляцию")
        try:
            result = self._simulator.run(task)
            if not isinstance(result, str) or not result.startswith(SIMULATED):
                raise ValueError(f"результат симулятора не помечен как {SIMULATED}")
            result.encode()  # SQLite cannot store lone surrogates
        except Exception as error:
            text = f"{type(error).__name__}: {error}".encode("utf-8", "backslashreplace").decode()
            return self._finish(task_id, Status.FAILED, "Симуляция завершилась ошибкой", error=text)
        except BaseException as stop:  # Ctrl+C or interpreter exit
            try:
                self.store.change(task_id, Status.INTERRUPTED, "Симуляция прервана до получения результата")
            except Exception as error:
                stop.add_note(f"Запуск симуляции записан, но запись её прерывания не подтверждена: {error}")
            raise
        return self._finish(task_id, Status.COMPLETED, f"Получен и сохранён результат ({SIMULATED})", result=result)

    def _finish(self, task_id: int, to: Status, note: str, **outcome: str) -> Task:
        try:
            return self.store.change(task_id, to, note, **outcome)
        except Exception as error:
            error.add_note("Запуск симуляции записан, но запись её итога не подтверждена")
            raise

    def mark_interrupted(self, task_id: int) -> Task:
        """For a task left RUNNING because the application was killed. Only the user decides this."""
        return self.store.change(task_id, Status.INTERRUPTED,
                                 "Пользователь отметил симуляцию как прерванную. Результата нет")
