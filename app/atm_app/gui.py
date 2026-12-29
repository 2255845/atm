"""The ATM window: python -B -m atm_app [database file]"""
import argparse
import tkinter as tk
import traceback
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from tkinter import font, messagebox, ttk

from .model import TRANSITIONS, Event, Project, Snapshot, Status, Task
from .service import Service
from .store import EmptyDatabase, Store

BANNER = "SIMULATION ONLY \N{EM DASH} NO REAL AGENTS OR PROVIDER ACCOUNTS ARE CONNECTED."
DEFAULT_DATABASE = Path(__file__).resolve().parent.parent / "data" / "atm.db"
NAMES = {Status.CREATED: "Создана", Status.ASSIGNED: "Назначена", Status.RUNNING: "Выполняется",
         Status.COMPLETED: "Завершена (симуляция)", Status.FAILED: "Ошибка", Status.INTERRUPTED: "Прервана"}
FONT = ("Segoe UI", 10)
EMPTY_FILE = ("Файл базы существует, но он пуст:\n{path}\n\n"
              "Если раньше в нём были проекты ATM, они могли быть потеряны. "
              "Тогда нажмите «Нет» и поищите резервную копию: файл останется как есть.\n\n"
              "«Да» начнёт в этом файле новую базу без прежних проектов. Начать новую базу?")


def local_time(text: str) -> str:
    """Stored UTC time shown in the computer's own time zone."""
    return datetime.fromisoformat(text).astimezone().strftime("%d.%m.%Y %H:%M:%S")


def describe(error: BaseException) -> str:
    return str(error) if isinstance(error, ValueError) else f"{type(error).__name__}: {error}"


def card_text(project: Project | None, task: Task | None) -> str:
    """Full names are here, because the lists cut them to the width of a column."""
    lines = ["Проект:", project.name] if project else []
    if task is None:
        return "\n".join(lines)
    lines += ["", "Задача:", task.title,
              "", f"Исполнитель: {'симулятор Claude' if task.assignee else 'не назначен'}",
              "", "Описание:", task.description or "(нет)"]
    if task.result is not None:
        lines += ["", "Результат:", task.result]
    if task.error is not None:
        lines += ["", "Ошибка симуляции, результата нет:", task.error]
    if task.status is Status.RUNNING:
        lines += ["", "Симуляция начата, но результат не сохранён. Если ATM был закрыт во время симуляции, отметьте "
                      "задачу как прерванную. Сама она не продолжится."]
    return "\n".join(lines)


def history_text(events: list[Event]) -> str:
    return "\n".join(f"{local_time(event.at)}  {f'{event.from_status.value} -> ' if event.from_status else ''}"
                     f"{event.to_status.value}\n{event.note}" for event in events)


class App:
    def __init__(self, root: tk.Tk, service: Service, path: Path) -> None:
        self.root, self.service, self.store = root, service, service.store
        self.ready = False  # the window shows what is in the database; without this nothing may be written
        self.wanted: tuple[int | None, int | None] = None, None  # project and task to show at the next refresh
        self.task: Task | None = None  # the task on the card
        self.rows: dict[ttk.Treeview, dict[str, tuple[str, ...]]] = {}

        root.title("ATM \N{EM DASH} только симуляция")
        scale = max(root.tk.call("tk", "scaling") / (96 / 72), 1)  # 1 is Windows at 100 %
        limit = root.winfo_screenwidth(), root.winfo_screenheight()
        root.geometry("x".join(str(min(int(size * scale), most)) for size, most in zip((1100, 700), limit)))
        root.minsize(*(min(int(size * scale), most) for size, most in zip((900, 600), limit)))
        ttk.Style(root).configure("Treeview", rowheight=font.nametofont("TkDefaultFont", root).metrics("linespace") + 4)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.report_callback_exception = lambda kind, error, trace: self.fail(error)

        tk.Label(root, text=BANNER, bg="#8a1c1c", fg="white", font=("Segoe UI", 11, "bold"), pady=8).pack(fill="x")
        ttk.Label(root, text=f"База данных: {path}", padding=(8, 2)).pack(side="bottom", fill="x")
        status = ttk.Frame(root, padding=(8, 0))
        status.pack(side="bottom", fill="x")
        self.refresh_button = ttk.Button(status, text="Обновить", command=self.refresh)
        self.refresh_button.pack(side="right", padx=(8, 0))
        self.feedback = self.text(status, 3)
        body = ttk.Frame(root, padding=8)
        body.pack(fill="both", expand=True)
        body.rowconfigure(0, weight=1)
        for column, (weight, build) in enumerate(((1, self.build_projects), (2, self.build_tasks),
                                                  (3, self.build_card))):
            body.columnconfigure(column, weight=weight, uniform="body")
            build(body).grid(row=0, column=column, sticky="nsew", padx=3)

        problem = self.load(None, None)
        last = next(reversed(self.rows[self.projects]), None)
        if last:
            problem = self.load(int(last), None)
        if problem:
            self.say_unread(problem)
        else:
            self.say("Выберите проект и задачу." if last else "Создайте первый проект.")

    def build_projects(self, parent: tk.Misc) -> ttk.LabelFrame:
        frame = ttk.LabelFrame(parent, text="Проекты (синтетические)", padding=6)
        self.project_name = tk.StringVar()
        self.project_button = ttk.Button(frame, text="Создать проект", command=self.create_project)
        self.project_button.pack(side="bottom", fill="x")
        ttk.Entry(frame, textvariable=self.project_name).pack(side="bottom", fill="x", pady=4)
        ttk.Label(frame, text="Название нового проекта").pack(side="bottom", anchor="w", pady=(6, 0))
        self.projects = self.table(frame, {"name": ("Проект", 100)})
        self.projects.bind("<<TreeviewSelect>>", lambda event: self.open_selected())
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
        self.tasks.bind("<<TreeviewSelect>>", lambda event: self.open_selected())
        return frame

    def build_card(self, parent: tk.Misc) -> ttk.LabelFrame:
        frame = ttk.LabelFrame(parent, text="Карточка задачи", padding=6)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure((2, 3), weight=1, uniform="text")
        self.headline = ttk.Label(frame, font=("Segoe UI", 12, "bold"))
        self.headline.grid(row=0, column=0, sticky="ew")
        actions = ttk.Frame(frame)
        actions.grid(row=1, column=0, sticky="ew", pady=6)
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
        details = ttk.Frame(frame)
        details.grid(row=2, column=0, sticky="nsew", pady=(0, 6))
        self.card = self.text(details, 4)
        history = ttk.LabelFrame(frame, text="История событий (местное время)", padding=4)
        history.grid(row=3, column=0, sticky="nsew")
        self.history = self.text(history, 4)
        return frame

    @staticmethod
    def text(parent: tk.Misc, height: int) -> tk.Text:
        """Read-only text that wraps and scrolls, so nothing in it can be cut off."""
        text = tk.Text(parent, height=height, width=20, wrap="word", state="disabled", font=FONT, padx=4, pady=2)
        scroll = ttk.Scrollbar(parent, command=text.yview)
        text.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        text.pack(side="left", fill="both", expand=True)
        return text

    @staticmethod
    def put(widget: tk.Text, text: str) -> None:
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)
        widget.configure(state="disabled")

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
        self.put(self.feedback, text)
        self.feedback.configure(bg="#e3f1e3" if good else "#f8d7d7", fg="#1d4d1d" if good else "#7a1212")

    def fail(self, error: BaseException) -> None:
        traceback.print_exception(error)
        self.say(f"ОШИБКА: {describe(error)}", False)

    def say_unread(self, error: Exception, earlier: str = "") -> None:
        self.say(f"{earlier}ОШИБКА: базу прочитать не удалось: {describe(error)}\n"
                 "Действия отключены. Нажмите «Обновить».", False)

    def load(self, project_id: int | None, task_id: int | None) -> Exception | None:
        """Read everything first and draw it only then. After a failed read the window is empty and cannot write."""
        self.wanted = project_id, task_id
        try:
            shown = self.store.snapshot(project_id, task_id)
            self.draw(shown)
            self.wanted = shown.project.id if shown.project else None, shown.task.id if shown.task else None
        except Exception as error:
            traceback.print_exception(error)
            self.draw(None)
            return error
        return None

    def draw(self, shown: Snapshot | None) -> None:
        self.ready = shown is not None
        self.task = shown.task if shown else None
        project = shown.project if shown else None
        self.fill(self.projects, {str(each.id): (each.name,) for each in shown.projects} if shown else {}, project)
        self.fill(self.tasks, {str(each.id): (each.title, NAMES[each.status]) for each in shown.tasks} if shown else {},
                  self.task)
        for button in (self.project_button, self.task_button):
            button.state(["!disabled" if self.ready else "disabled"])
        for target, button in self.buttons.items():
            button.state(["!disabled" if self.task and target in TRANSITIONS[self.task.status] else "disabled"])
        self.headline.configure(text=f"#{self.task.id} \N{EM DASH} {NAMES[self.task.status]}" if self.task
                                else "Задача не выбрана" if shown else "Нет данных")
        self.put(self.card, card_text(project, self.task))
        self.put(self.history, history_text(shown.events) if shown else "")

    def fill(self, table: ttk.Treeview, rows: dict[str, tuple[str, ...]], chosen: Project | Task | None) -> None:
        """Touch the list only if it differs: every change of the selection makes Tk call open_selected again."""
        if self.rows.get(table) != rows:
            table.delete(*table.get_children())
            for item, values in rows.items():
                table.insert("", "end", iid=item, values=values)
            self.rows[table] = rows
        selection = (str(chosen.id),) if chosen else ()
        if table.selection() != selection:
            table.selection_set(selection)
        if selection:
            table.see(selection[0])

    def open_selected(self) -> None:
        """Only reads. Opening a card never changes or starts a task."""
        if self.ready:  # an emptied window waits for the user to refresh it
            chosen = self.selected(self.projects), self.selected(self.tasks)
            # Tk also calls this after each redraw. The report about the action that led to it must stay readable
            earlier = self.feedback.get("1.0", "end-1c") + "\n" if chosen == self.wanted else ""
            problem = self.load(*chosen)
            if problem:
                self.say_unread(problem, earlier)

    def refresh(self) -> None:
        problem = self.load(*self.wanted)
        if problem:
            self.say_unread(problem)
        else:
            self.say("Экран обновлён.")

    def save(self, action: Callable[[], Project | Task]) -> Project | Task | None:
        """Write to the database. None means that the action failed and the user has been told so."""
        if not self.ready:  # the buttons are disabled too; an unseen earlier change must not be repeated blindly
            self.say("ОШИБКА: ничего не сделано, экран не обновлён. Сначала нажмите «Обновить».", False)
            return None
        try:
            return action()
        except Exception as error:
            traceback.print_exception(error)
            reason = getattr(error, "__notes__", ["не сохранено"])[0]
            text = f"ОШИБКА: {reason}: {describe(error)}"
            problem = self.load(*self.wanted)  # the task may have been changed elsewhere, or partly by this action
            if problem:
                text += f"\nЭкран обновить тоже не удалось: {describe(problem)}. Нажмите «Обновить»."
            self.say(text, False)
            return None

    def saved(self, project_id: int, task_id: int | None, text: str, good: bool = True) -> None:
        """Called after a successful write. From here on only the screen can fail, never the saved change."""
        problem = self.load(project_id, task_id)
        if problem:
            self.say(f"СОХРАНЕНО: {text}\nНо экран обновить не удалось: {describe(problem)}. "
                     "Не повторяйте действие, нажмите «Обновить».", False)
        else:
            self.say(text, good)

    def create_project(self) -> None:
        project = self.save(lambda: self.store.create_project(self.project_name.get()))
        if project:
            self.project_name.set("")
            self.saved(project.id, None, f"Проект #{project.id} создан: {project.name}")

    def create_task(self) -> None:
        project_id = self.wanted[0]
        if self.ready and project_id is None:
            return self.say("ОШИБКА: сначала выберите или создайте проект", False)
        task = self.save(lambda: self.store.create_task(project_id, self.task_title.get(),
                                                        self.description.get("1.0", "end-1c")))
        if task:
            self.task_title.set("")
            self.description.delete("1.0", "end")
            self.saved(project_id, task.id, f"Задача #{task.id} создана. Ничего не запущено.")

    def act(self, action: Callable[[int], Task]) -> None:
        """Do one action on the task that the card shows."""
        shown = self.task
        if self.ready and shown is None:
            return
        task = self.save(lambda: action(shown.id))
        if task:
            self.saved(task.project_id, task.id, f"Задача #{task.id}: {NAMES[task.status].lower()}.",
                       task.status not in (Status.FAILED, Status.INTERRUPTED))

    def close(self) -> None:
        self.store.close()
        self.root.destroy()


def open_store(root: tk.Tk, path: Path) -> Store | None:
    """None if the user refused to start a new database in an existing empty file."""
    try:
        return Store(path)
    except EmptyDatabase:
        if not messagebox.askyesno("ATM", EMPTY_FILE.format(path=path), icon="warning", default="no", parent=root):
            return None
        return Store(path, confirmed_empty=True)


def main() -> None:
    parser = argparse.ArgumentParser(prog="atm_app", description="ATM: local application, simulation only.")
    parser.add_argument("database", type=Path, nargs="?", default=DEFAULT_DATABASE,
                        help="database file, created if missing (default: data/atm.db in the application folder)")
    path = parser.parse_args().database.absolute()
    root = tk.Tk()
    root.withdraw()
    try:
        if path == DEFAULT_DATABASE:
            path.parent.mkdir(exist_ok=True)
        store = open_store(root, path)
    except Exception as error:
        messagebox.showerror("ATM", f"Не удалось открыть базу данных:\n{path}\n\n{error}", parent=root)
        root.destroy()
        raise SystemExit(1)
    if store is None:
        root.destroy()
        raise SystemExit(1)
    App(root, Service(store), path)
    root.deiconify()
    root.mainloop()


if __name__ == "__main__":
    main()
