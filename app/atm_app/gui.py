"""The ATM window: python -B -m atm_app [database file]"""
import argparse
import tkinter as tk
import traceback
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, ttk

from .model import TRANSITIONS, Status, Task
from .service import Service
from .store import Store

BANNER = "SIMULATION ONLY \N{EM DASH} NO REAL AGENTS OR PROVIDER ACCOUNTS ARE CONNECTED."
DEFAULT_DATABASE = Path(__file__).resolve().parent.parent / "data" / "atm.db"
NAMES = {Status.CREATED: "Создана", Status.ASSIGNED: "Назначена", Status.RUNNING: "Выполняется",
         Status.COMPLETED: "Завершена (симуляция)", Status.FAILED: "Ошибка", Status.INTERRUPTED: "Прервана"}
FONT = ("Segoe UI", 10)


def local_time(text: str) -> str:
    """Stored UTC time shown in the computer's own time zone."""
    return datetime.fromisoformat(text).astimezone().strftime("%d.%m.%Y %H:%M:%S")


def card_text(task: Task) -> str:
    lines = [f"Исполнитель: {'симулятор Claude' if task.assignee else 'не назначен'}",
             "", "Описание:", task.description or "(нет)"]
    if task.result is not None:
        lines += ["", "Результат:", task.result]
    if task.error is not None:
        lines += ["", "Ошибка симуляции, результата нет:", task.error]
    if task.status is Status.RUNNING:
        lines += ["", "Симуляция начата, но результат не сохранён. Если ATM был закрыт во время симуляции, отметьте "
                      "задачу как прерванную. Сама она не продолжится."]
    return "\n".join(lines)


class App:
    def __init__(self, root: tk.Tk, service: Service, path: Path) -> None:
        self.root, self.service, self.store = root, service, service.store
        root.title("ATM \N{EM DASH} только симуляция")
        root.geometry("1100x700")
        root.minsize(900, 600)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.report_callback_exception = lambda kind, error, trace: self.fail(error)

        tk.Label(root, text=BANNER, bg="#8a1c1c", fg="white", font=("Segoe UI", 11, "bold"), pady=8).pack(fill="x")
        ttk.Label(root, text=f"База данных: {path}", padding=(8, 2)).pack(side="bottom", fill="x")
        self.feedback = tk.Label(root, anchor="w", justify="left", padx=8, pady=6, font=FONT)
        self.feedback.pack(side="bottom", fill="x")
        self.feedback.bind("<Configure>", lambda event: self.feedback.configure(wraplength=max(event.width - 16, 100)))
        body = ttk.Frame(root, padding=8)
        body.pack(fill="both", expand=True)
        body.rowconfigure(0, weight=1)
        for column, (weight, build) in enumerate(((1, self.build_projects), (2, self.build_tasks),
                                                  (3, self.build_card))):
            body.columnconfigure(column, weight=weight, uniform="body")
            build(body).grid(row=0, column=column, sticky="nsew", padx=3)

        self.refresh()
        projects = self.projects.get_children()
        if projects:
            self.projects.selection_set(projects[-1])
        self.say("Выберите проект и задачу." if projects else "Создайте первый проект.")

    def build_projects(self, parent: tk.Misc) -> ttk.LabelFrame:
        frame = ttk.LabelFrame(parent, text="Проекты (синтетические)", padding=6)
        self.project_name = tk.StringVar()
        self.project_button = ttk.Button(frame, text="Создать проект", command=self.create_project)
        self.project_button.pack(side="bottom", fill="x")
        ttk.Entry(frame, textvariable=self.project_name).pack(side="bottom", fill="x", pady=4)
        ttk.Label(frame, text="Название нового проекта").pack(side="bottom", anchor="w", pady=(6, 0))
        self.projects = self.table(frame, {"name": ("Проект", 100)})
        self.projects.bind("<<TreeviewSelect>>", lambda event: self.show_tasks())
        return frame

    def build_tasks(self, parent: tk.Misc) -> ttk.LabelFrame:
        frame = ttk.LabelFrame(parent, text="Задачи проекта", padding=6)
        self.task_title = tk.StringVar()
        self.task_button = ttk.Button(frame, text="Создать задачу", command=self.create_task)
        self.task_button.pack(side="bottom", fill="x")
        self.description = tk.Text(frame, height=5, width=20, wrap="word", font=FONT)
        self.description.pack(side="bottom", fill="x", pady=4)
        ttk.Label(frame, text="Описание").pack(side="bottom", anchor="w")
        ttk.Entry(frame, textvariable=self.task_title).pack(side="bottom", fill="x", pady=4)
        ttk.Label(frame, text="Название новой задачи").pack(side="bottom", anchor="w", pady=(6, 0))
        self.tasks = self.table(frame, {"title": ("Задача", 140), "status": ("Состояние", 130)})
        self.tasks.bind("<<TreeviewSelect>>", lambda event: self.show_card())
        return frame

    def build_card(self, parent: tk.Misc) -> ttk.LabelFrame:
        frame = ttk.LabelFrame(parent, text="Карточка задачи", padding=6)
        self.headline = ttk.Label(frame, font=("Segoe UI", 12, "bold"), wraplength=400)
        self.headline.pack(fill="x")
        self.headline.bind("<Configure>", lambda event: self.headline.configure(wraplength=max(event.width - 8, 100)))
        actions = ttk.Frame(frame)
        actions.pack(fill="x", pady=6)
        self.buttons = {
            Status.ASSIGNED: ttk.Button(actions, text="Назначить симулятору Claude",
                                        command=lambda: self.act(self.service.assign)),
            Status.RUNNING: ttk.Button(actions, text="Запустить симуляцию",
                                       command=lambda: self.act(self.service.simulate)),
            Status.INTERRUPTED: ttk.Button(actions, text="Отметить как прерванную",
                                           command=lambda: self.act(self.service.mark_interrupted)),
        }
        for button in self.buttons.values():
            button.pack(fill="x", pady=1)
        history = ttk.LabelFrame(frame, text="История событий (местное время)", padding=4)
        history.pack(side="bottom", fill="both", expand=True)
        self.history = self.table(history, {"at": ("Время", 125), "change": ("Переход", 140), "note": ("Событие", 180)})
        self.card = tk.Text(frame, height=10, width=30, wrap="word", state="disabled", font=FONT)
        self.card.pack(fill="both", expand=True, pady=(0, 6))
        return frame

    @staticmethod
    def table(parent: tk.Misc, columns: dict[str, tuple[str, int]]) -> ttk.Treeview:
        table = ttk.Treeview(parent, columns=list(columns), show="headings", selectmode="browse", height=5)
        for name, (text, width) in columns.items():
            table.heading(name, text=text, anchor="w")
            table.column(name, width=width, minwidth=60, stretch=True)
        scroll = ttk.Scrollbar(parent, command=table.yview)
        table.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        table.pack(fill="both", expand=True)
        return table

    @staticmethod
    def selected(table: ttk.Treeview) -> int | None:
        return next((int(item) for item in table.selection()), None)

    def say(self, text: str, good: bool = True) -> None:
        self.feedback.configure(text=text, bg="#e3f1e3" if good else "#f8d7d7", fg="#1d4d1d" if good else "#7a1212")

    def fail(self, error: BaseException) -> None:
        traceback.print_exception(error)
        text = str(error) if isinstance(error, ValueError) else f"{type(error).__name__}: {error}"
        self.say(f"ОШИБКА: {text}", False)

    def refresh(self) -> None:
        """Reload everything from the database and keep the selection. Nothing on screen is the only copy."""
        chosen = self.selected(self.projects)
        self.projects.delete(*self.projects.get_children())
        for project in self.store.projects():
            self.projects.insert("", "end", iid=str(project.id), values=(project.name,))
        if chosen is not None:
            self.projects.selection_set(str(chosen))
        self.show_tasks()

    def show_tasks(self) -> None:
        project, chosen = self.selected(self.projects), self.selected(self.tasks)
        self.tasks.delete(*self.tasks.get_children())
        for task in self.store.tasks(project) if project is not None else ():
            self.tasks.insert("", "end", iid=str(task.id), values=(task.title, NAMES[task.status]))
        if chosen is not None and self.tasks.exists(str(chosen)):
            self.tasks.selection_set(str(chosen))
            self.tasks.see(str(chosen))
        self.show_card()

    def show_card(self) -> None:
        """Only reads. Opening a card never changes or starts a task."""
        chosen, task, events = self.selected(self.tasks), None, []
        try:
            if chosen is not None:
                task, events = self.store.task(chosen), self.store.events(chosen)
        finally:  # after a failed read, show nothing rather than the previous task
            self.headline.configure(text=f"#{task.id} {task.title} \N{EM DASH} {NAMES[task.status]}" if task
                                    else "Задача не выбрана")
            for target, button in self.buttons.items():
                button.state(["!disabled" if task and target in TRANSITIONS[task.status] else "disabled"])
            self.card.configure(state="normal")
            self.card.delete("1.0", "end")
            self.card.insert("1.0", card_text(task) if task else "")
            self.card.configure(state="disabled")
            self.history.delete(*self.history.get_children())
            for event in events:
                before = f"{event.from_status.value} \N{RIGHTWARDS ARROW} " if event.from_status else ""
                self.history.insert("", "end", values=(local_time(event.at), before + event.to_status.value,
                                                       event.note))

    def create_project(self) -> None:
        try:
            project = self.store.create_project(self.project_name.get())
        except Exception as error:
            return self.fail(error)
        self.project_name.set("")
        self.refresh()
        self.projects.selection_set(str(project.id))
        self.show_tasks()
        self.say(f"Проект «{project.name}» создан.")

    def create_task(self) -> None:
        project = self.selected(self.projects)
        if project is None:
            return self.say("ОШИБКА: сначала выберите или создайте проект", False)
        try:
            task = self.store.create_task(project, self.task_title.get(), self.description.get("1.0", "end-1c"))
        except Exception as error:
            return self.fail(error)
        self.task_title.set("")
        self.description.delete("1.0", "end")
        self.show_tasks()
        self.tasks.selection_set(str(task.id))
        self.tasks.see(str(task.id))
        self.show_card()
        self.say(f"Задача #{task.id} создана. Ничего не запущено.")

    def act(self, action: Callable[[int], Task]) -> None:
        """Do one action on the open task, then reload, because a failed action may already have changed the task."""
        chosen = self.selected(self.tasks)
        if chosen is None:
            return
        try:
            task = action(chosen)
        except Exception as error:
            self.refresh()
            return self.fail(error)
        self.refresh()
        self.say(f"Задача #{task.id}: {NAMES[task.status].lower()}.",
                 task.status not in (Status.FAILED, Status.INTERRUPTED))

    def close(self) -> None:
        self.store.close()
        self.root.destroy()


def main() -> None:
    parser = argparse.ArgumentParser(prog="atm_app", description="ATM: local application, simulation only.")
    parser.add_argument("database", type=Path, nargs="?", default=DEFAULT_DATABASE,
                        help="database file, created if missing (default: data/atm.db in the application folder)")
    path = parser.parse_args().database.absolute()
    root = tk.Tk()
    try:
        if path == DEFAULT_DATABASE:
            path.parent.mkdir(exist_ok=True)
        store = Store(path)
    except Exception as error:
        root.withdraw()
        messagebox.showerror("ATM", f"Не удалось открыть базу данных:\n{path}\n\n{error}", parent=root)
        root.destroy()
        raise SystemExit(1)
    App(root, Service(store), path)
    root.mainloop()


if __name__ == "__main__":
    main()
