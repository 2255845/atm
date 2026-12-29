"""The ATM window: python -B -m atm_app [database file]"""
import argparse
import contextlib
import os
import sys
import tkinter as tk
import traceback
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from tkinter import font, messagebox, ttk

from .model import TRANSITIONS, Event, Kind, Operation, Phase, Project, Snapshot, State, Status, Task
from .presenter import DisplayError, Line, Receipt, Report, safe
from .service import Service
from .store import (STUCK, Migration, NeedsMigration, NeedsRecovery, OpenOperation, Outcome, Publication, Store,
                    create_database, exists, message, migrate_database, old_copies, recover_database, write_notice)

BANNER = "SIMULATION ONLY \N{EM DASH} NO REAL AGENTS OR PROVIDER ACCOUNTS ARE CONNECTED."
DEFAULT_DATABASE = Path(__file__).resolve().parent.parent / "data" / "atm.db"
NAMES = {Status.CREATED: "Создана", Status.ASSIGNED: "Назначена", Status.RUNNING: "Выполняется",
         Status.COMPLETED: "Завершена (симуляция)", Status.FAILED: "Ошибка", Status.INTERRUPTED: "Прервана"}
FONT = ("Segoe UI", 10)
TITLE = "ATM \N{EM DASH} только симуляция"
CREATED = "Новая база создана:\n{path}\n\nЗапустите ATM ещё раз, чтобы начать работу."
CREATED_BESIDE = ("Новая база создана:\n{path}\n\nНо рядом появился файл: {names}. ATM её не открывал. "
                  "Не удаляйте файл, пока не выясните, какая программа его создала.")
RECOVER = ("База:\n{path}\n\n{found} Закройте другие окна ATM.\n\n"
           "Восстановить данные в новый файл рядом? Исходные файлы не изменятся.")
RECOVERED = ("Данные сохранены в новый файл:\n{new.path}\n\n"
             "Проектов: {new.projects}, задач: {new.tasks}, событий: {new.events}. Проверьте, что это похоже на "
             "правду: ATM не может полностью доказать, что файлы рядом относились именно к этой базе.\n\n"
             "Исходные файлы не изменены. Чтобы вернуть прежнее имя, перенесите старую базу вместе с файлами -journal, "
             "-wal и -shm в другую папку и переименуйте новый файл. Затем запустите ATM снова.")
MIGRATE = ("База:\n{path}\n\nОна создана прежней версией ATM. Эта версия хранит список операций и строже проверяет "
           "каждую запись, поэтому формат нужно обновить. Сначала ATM сохранит рядом копию прежней базы и проверит её. "
           "Проекты, задачи и история не изменятся, но прежняя версия ATM обновлённую базу не откроет.\n\n{copies}"
           "Закройте другие окна ATM. Обновить базу? Если нет, ATM её не изменит и не откроет.")
COPIES = ("Рядом уже есть копии, сделанные раньше: {names}. Возможно, прошлое обновление было прервано. ATM их не "
          "открывал и не проверял.\n\n")
COPY = "Копия прежней базы:\n{done.backup}\n{checked} Сейчас: {done.copy.value}."
COPY_UNCERTAIN = ("Копия прежней базы могла быть создана, но точно это не известно:\n{done.backup}\n{checked} "
                  "Файл с этим именем сейчас: {done.copy.value}.")
MIGRATED = "База обновлена. Проектов: {}, задач: {}, событий: {}.\n\n{copy}\n\nATM её не удалит и не изменит."
CLOSE_FAILED = "\n\nНо при обновлении была ошибка: {problems}.\n\nATM сейчас закроется. Запустите его снова."
MIGRATION_FAILED = ("База:\n{path}\n\nНЕ ОБНОВЛЕНА. Проверено: в ней ничего не изменилось. Причина: {problems}.\n\n{copy}\n\n"
                    "Обновление можно повторить: запустите ATM снова.")
MIGRATION_UNKNOWN = ("База:\n{path}\n\nНЕИЗВЕСТНО, правильно ли завершилось обновление. Причина: {problems}.\n\n{copy}\n\n"
                     "Закройте все окна ATM. Не восстанавливайте копию, не повторяйте обновление, ничего не удаляйте, не "
                     "переименовывайте и не заменяйте. Сохраните базу, копию и все файлы рядом с ними. Восстанавливать "
                     "копию можно, только если проверены и исходная база, и копия. ATM сам этого не делает.")
KINDS = {Kind.PROJECT: "создание проекта", Kind.TASK: "создание задачи", Kind.ASSIGN: "назначение задачи",
         Kind.START: "запуск симуляции задачи", Kind.OUTCOME: "итог симуляции задачи",
         Kind.INTERRUPT: "прерывание задачи"}


def name(operation: Operation, digits: int = 8) -> str:
    """What was requested, in words, with the beginning of the token to tell equal requests apart."""
    number = f" #{operation.task_id}" if operation.task_id else ""
    return f"{KINDS[operation.kind]}{number} «{operation.subject}» (операция {operation.token[:digits]})"


def tell(operation: Operation, mine: bool, start: Operation | None = None, digits: int = 8) -> tuple[str, bool, bool]:
    """The text about one operation, whether it is good news, and whether anything is or may be saved.

    start is the saved start of the simulation, if the text about its outcome has to tell about both.
    """
    number, token = operation.task_id, f"(операция {operation.token[:digits]})"
    run = f"СОХРАНЕНО: запуск задачи #{number}" if operation.kind is Kind.OUTCOME else ""
    if run:
        run += f" (операция {start.token[:digits]}). " if start else ". "
    if operation.state is State.APPLIED:
        if operation.kind is Kind.PROJECT:
            return f"СОХРАНЕНО: проект #{operation.project_id} создан: {operation.subject} {token}", True, True
        if operation.kind is Kind.TASK:
            return f"СОХРАНЕНО: задача #{number} создана {token}. Ничего не запущено.", True, True
        text = f"СОХРАНЕНО: задача #{number}: {NAMES[operation.result].lower()} {token}."
        if start:
            text += f" Запуск тоже сохранён (операция {start.token[:digits]})."
        return text, operation.result not in (Status.FAILED, Status.INTERRUPTED), True
    what = f"итог {token}" if run else name(operation, digits)
    if operation.phase is Phase.STARTED:
        return (f"{run}НЕ ПОДТВЕРЖДЕНО: изменение начато, но его отмену проверить не удалось: {what}. Не повторяйте это "
                "действие, в том числе в другом окне. Закройте ATM и запустите его снова: он проверит базу и ответит "
                "точно.", False, True)
    if operation.state is None:
        ran = " Симулятор не запускался." if operation.kind is Kind.START else ""
        if operation.phase is Phase.REQUESTED:
            return (f"{run}НЕИЗВЕСТНО, записано ли намерение: {what}. Само изменение не начиналось и не сохранено.{ran} "
                    "Не повторяйте это действие, в том числе в другом окне. Нажмите «Обновить»: ATM проверит базу.",
                    False, True)
        return (f"{run}НЕИЗВЕСТНО, сохранено ли: {what}.{ran} Не повторяйте это действие, в том числе в другом окне. "
                "Нажмите «Обновить»: ATM проверит базу.", False, True)
    if operation.state is State.INTENT and mine:
        return (f"{run}НЕ ЗАВЕРШЕНО: {name(operation, digits)}. Изменение не сохранено, но операция ещё открыта. Не "
                "повторяйте это действие, в том числе в другом окне. Нажмите «Обновить»: ATM её закроет.", False, True)
    if operation.state is State.INTENT:
        return (f"{run}НЕ ЗАВЕРШЕНО: {name(operation, digits)}, начато в другом окне или в прошлый раз. Не повторяйте "
                "это действие. Пока оно не разобрано, ATM ничего не меняет. Нажмите «Разобрать операцию»: ATM точно "
                "узнает, сохранено ли оно. Если другое окно ещё работает над ним, оно получит отказ.", False, True)
    if run:
        return f"{run}Итог не сохранён {token}.", False, True
    return (f"ОШИБКА: не сохранено {token}" if mine else f"НЕ СОХРАНЕНО: {what}. Можно повторить."), False, False


def compose(own: list[Operation], others: list[Operation], trouble: str) -> Report:
    """One message about everything that the user has not seen yet, however much it is: the field scrolls.

    What is unresolved comes first, and in each part this window's own action. Each line names its operations, so
    that what is missing on the screen cannot pass for shown.
    """
    if not own and not others:
        return Report.plain(f"ОШИБКА: не сохранено: {trouble}" if trouble
                            else "ОШИБКА: действие прервано, не сохранено", False, False)
    tokens = {each.token for each in (*own, *others)}
    digits = 8 if len({token[:8] for token in tokens}) == len(tokens) else 32
    open_lines, lines, good, saved = [], [], True, False
    for group, mine in ((own, True), (others, False)):
        for position, each in enumerate(group):
            before = group[position - 1] if position else None
            after = group[position + 1] if position + 1 < len(group) else None
            if each.kind is Kind.START and each.state is State.APPLIED and after and after.kind is Kind.OUTCOME:
                continue  # the text about the outcome names the start as well
            start = before if each.kind is Kind.OUTCOME and before and before.kind is Kind.START else None
            if start and start.state is not State.APPLIED:
                continue  # nothing was started
            text, fine, kept = tell(each, mine, start, digits)
            if mine and trouble:
                if each.state is State.APPLIED:
                    text += f" При записи была ошибка, но проверка базы подтвердила сохранение: {trouble}"
                else:
                    text += f" Причина: {trouble}" if kept else f": {trouble}"
            (lines if each.settled else open_lines).append(Line(text, (start, each) if start else (each,)))
            good, saved = good and fine, saved or kept
    if not own and trouble:
        open_lines.insert(0, Line(f"ОШИБКА: не сохранено: {trouble}"))
        good = False
    lines = open_lines + lines
    if len(lines) > 2:
        lines.insert(0, Line(f"Сообщений: {len(lines)}. Прокрутите, чтобы прочитать все."))
    return Report(tuple(lines), good, saved)


def notice_text(path: Path, operations: list[Operation]) -> str:
    """For the file that is written when the window cannot show anything. Errors are left out: they may be long."""
    known = {State.APPLIED: "СОХРАНЕНО", State.ABANDONED: "не сохранено",
             State.INTENT: "НЕ ЗАВЕРШЕНО: не сохранено, но операция ещё открыта", None: "НЕИЗВЕСТНО, сохранено ли"}

    def state(each: Operation) -> str:
        if each.phase is Phase.STARTED:
            return "НЕ ПОДТВЕРЖДЕНО: изменение начато, но его отмену проверить не удалось"
        if each.state is None and each.phase is Phase.REQUESTED:
            return "НЕИЗВЕСТНО, записано ли намерение (само изменение не начиналось)"
        return known[each.state]

    return "\n".join((
        f"ATM, {datetime.now():%d.%m.%Y %H:%M:%S}. Окно не смогло показать это сообщение.", f"База: {path}", "",
        *(f"{state(each)}: {name(each)}" for each in operations), "",
        "Не повторяйте то, что сохранено, не завершено, не подтверждено или неизвестно. Запустите ATM снова: он "
        "проверит базу и покажет точный ответ.",
        "ATM этот файл не читает, не меняет и не удаляет. Прочитав, его можно удалить.", ""))


@dataclass(frozen=True)
class Input:
    """A field whose text has been sent to the database. It is cleared only if the user has not changed it since."""
    read: Callable[[], str]
    clear: Callable[[], None]
    sent: str

    def forget(self) -> None:
        if self.read() == self.sent:
            self.clear()


class Screen:
    """The field for messages, as a Presenter needs it."""

    def __init__(self, root: tk.Tk, field: tk.Text) -> None:
        self.root, self.field = root, field
        self.count = 0
        root.bind("<Unmap>", self.hidden, add="+")  # withdrawn or minimized

    def hidden(self, event: tk.Event) -> None:
        if event.widget is self.root:
            self.count += 1

    def show(self, text: str, good: bool) -> None:
        place = self.field.yview()[0] if self.field.get("1.0", "end-1c") == text else 0.0
        App.put(self.field, text)
        self.field.configure(bg="#e3f1e3" if good else "#f8d7d7", fg="#1d4d1d" if good else "#7a1212")
        self.field.yview_moveto(place)  # the same text again: whoever is reading it stays where they are
        self.field.edit_modified(False)

    def changes(self) -> int:
        """Tk keeps a flag for every change of the text, also for one that has been taken back."""
        if self.field.edit_modified():
            self.count += 1
            self.field.edit_modified(False)
        return self.count

    def read(self) -> str:
        return self.field.get("1.0", "end-1c")

    def visible(self) -> bool:
        return bool(self.root.winfo_viewable())


def log(error: BaseException) -> None:
    """The traceback, but without the text that SQLite repeats when it cannot decode it."""
    with contextlib.suppress(Exception):  # there is no stderr without a console
        text = "".join(traceback.format_exception(error))
        waiting, known = [error], set()
        while waiting:
            each = waiting.pop()
            if each is None or id(each) in known:
                continue
            known.add(id(each))
            waiting += each.__cause__, each.__context__
            if "decode" in str(each):
                text = text.replace(str(each), message(each))
        print(text, end="", file=sys.stderr)


def local_time(text: str) -> str:
    """Stored UTC time shown in the computer's own time zone."""
    return datetime.fromisoformat(text).astimezone().strftime("%d.%m.%Y %H:%M:%S")


def describe(error: BaseException) -> str:
    """ATM's own refusals have the text that the user needs, in paragraphs. Others are cut to one safe line."""
    return "\n".join(map(safe, str(error).split("\n"))) if isinstance(error, ValueError) else message(error)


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
        # While locked, nothing may be written. Only the ends of reload() and confirm() unlock, after the complete
        # report has been on the visible screen and its results have been marked as seen
        self.locked = True
        self.waiting = False  # everything is drawn, and only the visible window is missing
        self.blocked: Operation | None = None  # left open by another window or an earlier run
        self.busy = False  # a write or a refresh is running; Tk must not start another refresh inside it
        self.report = Report.plain("Создайте первый проект.")
        self.trouble = ""  # the error of the last action
        self.following = False  # the result of the last action has not been shown yet
        # What the message is about, by token. It stays until the user's next action, so that a refresh which only Tk
        # has asked for cannot replace a result that has just appeared
        self.own: dict[str, Operation] = {}
        self.others: dict[str, Operation] = {}  # of other windows or earlier runs
        self.seen: set[str] = set()  # acknowledged in the database
        self.started = False  # the first screen is complete
        self.inputs: tuple[Input, ...] = ()  # fields of the last action, to be cleared if it is saved
        self.noticed: str | None = None  # what the last notice file says, so that a refresh does not write it again
        self.failed = False  # Tk has reported an error since the last refresh began
        self.path = path
        self.wanted: tuple[int | None, int | None] = None, None  # project and task to show at the next refresh
        self.task: Task | None = None  # the task on the card
        self.rows: dict[ttk.Treeview, dict[str, tuple[str, ...]]] = {}

        root.title(TITLE)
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
        side = ttk.Frame(status)
        side.pack(side="right", padx=(8, 0))
        self.refresh_button = ttk.Button(side, text="Обновить", command=self.refresh)
        self.refresh_button.pack(fill="x")
        self.settle_button = ttk.Button(side, text="Разобрать операцию", command=self.settle)
        self.settle_button.pack(fill="x", pady=(2, 0))
        self.feedback = self.text(status, 3)
        self.presenter = self.store.presenter(Screen(root, self.feedback))
        body = ttk.Frame(root, padding=8)
        body.pack(fill="both", expand=True)
        body.rowconfigure(0, weight=1)
        for column, (weight, build) in enumerate(((1, self.build_projects), (2, self.build_tasks),
                                                  (3, self.build_card))):
            body.columnconfigure(column, weight=weight, uniform="body")
            build(body).grid(row=0, column=column, sticky="nsew", padx=3)

        if self.reload() and self.rows[self.projects]:
            self.wanted = int(next(reversed(self.rows[self.projects]))), None
            if self.report.saved is None:
                self.report = Report.plain("Выберите проект и задачу.")
            self.reload()
        self.started = True
        root.bind("<Map>", lambda event: self.confirm() if event.widget is root else None, add="+")
        self.confirm()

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
        """Read-only text that wraps and scrolls, also with the keyboard, so nothing in it can be cut off."""
        text = tk.Text(parent, height=height, width=20, wrap="word", state="disabled", font=FONT, padx=4, pady=2,
                       takefocus=True, highlightthickness=1)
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
        """Show a message that takes the place of the report. DisplayError if it is not there completely."""
        self.presenter.show(Report.plain(text, good))

    def fail(self, error: BaseException) -> None:
        """An error that nobody expected, reported by Tk. The window may be half drawn, so it must be refreshed."""
        self.locked = self.failed = True
        log(error)
        self.show_failure(error)

    def show_failure(self, error: BaseException) -> None:
        self.waiting = False  # there is nothing on the screen that only had to become visible
        self.blank()
        if self.report.saved:
            text = (f"{self.report.text}\nНо экран обновить не удалось: {describe(error)}. "
                    "Не повторяйте действие, нажмите «Обновить».")
        elif self.report.saved is False:
            text = f"{self.report.text}\nЭкран обновить тоже не удалось: {describe(error)}. Нажмите «Обновить»."
        else:
            text = f"ОШИБКА: экран обновить не удалось: {describe(error)}\nДействия отключены. Нажмите «Обновить»."
        self.announce(text)

    def announce(self, text: str) -> None:
        """Try one channel after another until one works. None of them unlocks the window."""
        with contextlib.suppress(Exception):
            print(text, file=sys.stderr)
        line = " ".join(text.split())
        for channel in (lambda: self.say(text, False), lambda: self.root.title(line),
                        lambda: messagebox.showerror("ATM", text, parent=self.root)):
            try:
                return channel()
            except Exception as error:
                log(error)
        if self.report.saved:  # Tk is of no use any more, and the user must learn that the action must not be repeated
            self.write_notice()

    def write_notice(self) -> None:
        """A convenience: the database itself remembers the operations. If it fails, nothing claims that it worked."""
        operations = [*self.own.values(), *self.others.values()]
        state = "\n".join(f"{each.token} {each.state}" for each in operations)
        if not operations or state == self.noticed:
            return
        try:
            self.store.notice(notice_text(self.path, operations))
            self.noticed = state
        except Exception as error:
            log(error)
            with contextlib.suppress(Exception):
                print("Файл с этим сообщением не сохранён.", file=sys.stderr)

    def blank(self) -> None:
        """Remove what may be out of date. Each step is tried even if the others fail; the lock does not need them."""
        self.task = None
        self.rows.clear()  # drawing may have stopped half-way, so the next attempt must not trust the lists
        for step in (lambda: self.projects.delete(*self.projects.get_children()),
                     lambda: self.tasks.delete(*self.tasks.get_children()),
                     lambda: self.headline.configure(text="Нет данных"),
                     lambda: self.put(self.card, ""), lambda: self.put(self.history, ""),
                     *(lambda button=button: button.state(["disabled"])
                       for button in (self.project_button, self.task_button, self.settle_button,
                                      *self.buttons.values()))):
            try:
                step()
            except Exception as error:
                log(error)

    def reload(self) -> bool:
        """Show the database. The window stays locked unless every step succeeds, so unlocking comes last.

        Returns whether everything is drawn. If the window is hidden, it waits, locked, for confirm().
        First the operations of this window are settled: a retry must not be possible before the answer is exact.
        """
        if self.busy:
            return False
        self.locked = self.busy = True
        self.failed = self.waiting = False
        try:
            self.store.settle()
            # An outcome whose start was not saved never existed, and the store has dropped it
            self.own = {token: each for token, each in self.own.items() if each.settled} | self.store.recent
            saved = [each for each in self.own.values() if each.state is State.APPLIED]
            if self.following and saved:
                self.wanted = saved[-1].project_id, saved[-1].task_id
            shown = self.store.snapshot(*self.wanted)
            selected = shown.project and shown.project.id, shown.task and shown.task.id
            if self.following and saved and self.wanted != selected:
                raise LookupError("в прочитанной базе нет сохранённой записи")
            found = {each.token: each for each in shown.operations if each.token not in self.own}
            told = {token: each for token, each in self.others.items() if token in self.seen}
            self.others = {**told, **found}
            self.blocked = next((each for each in found.values() if not each.settled), None)
            if self.own or self.others:
                self.report = compose([*self.own.values()], [*self.others.values()], self.trouble)
            if self.following and saved:
                for each in self.inputs:
                    each.forget()
            self.draw(shown)
            self.wanted = selected
            self.root.title(TITLE)  # a failure may have been reported there
            receipt = self.presenter.show(self.report)  # an error if a part of it is missing on the screen
            self.enable(shown)
            self.conclude(receipt)
        except Exception as error:
            log(error)
            self.show_failure(error)
            return False
        finally:
            self.busy = False
        self.following, self.inputs, self.noticed = False, (), None
        self.locked = self.waiting
        return True

    def confirm(self) -> None:
        """The window has appeared, for the first time or again. Whatever was shown before that proves nothing now."""
        if not self.started or self.busy or self.locked and not self.waiting or not self.root.winfo_viewable():
            return
        self.locked = self.busy = True
        self.failed = self.waiting = False
        try:
            self.conclude(self.presenter.show(self.report))
        except Exception as error:
            return self.fail(error)
        finally:
            self.busy = False
        self.locked = self.waiting

    def conclude(self, receipt: Receipt | None) -> None:
        """The last step before the window is unlocked. An error means that it must stay locked.

        The report must still be on the screen, as it was read back. Then its results are marked as seen. If only
        that fails, in the database, the report was shown all the same: the window can be used, and the next refresh
        or start shows the results once more. But not if the failed change is still open: then nothing can be written.
        """
        if self.failed:
            raise RuntimeError("во время обновления произошла ошибка окна")
        tokens = {each.token for each in self.report.results}
        if receipt is None or not self.started:
            self.waiting = True
        elif tokens <= self.seen:
            self.presenter.check(receipt)
        else:
            try:
                self.presenter.acknowledge(receipt)
                self.seen |= tokens
            except DisplayError:
                raise
            except Exception as error:
                log(error)
                if self.store.stuck:
                    raise OpenOperation(STUCK) from error

    def forget(self) -> None:
        """The user goes on, so the last message has done its work. What is not acknowledged comes back by itself."""
        self.own, self.others, self.trouble = {}, {}, ""

    def draw(self, shown: Snapshot) -> None:
        self.task = shown.task
        self.fill(self.projects, {str(each.id): (each.name,) for each in shown.projects}, shown.project)
        self.fill(self.tasks, {str(each.id): (each.title, NAMES[each.status]) for each in shown.tasks}, shown.task)
        self.headline.configure(text=f"#{shown.task.id} \N{EM DASH} {NAMES[shown.task.status]}" if shown.task
                                else "Задача не выбрана")
        self.put(self.card, card_text(shown.project, shown.task))
        self.put(self.history, history_text(shown.events))

    def enable(self, shown: Snapshot) -> None:
        def allow(button: ttk.Button, allowed: bool) -> None:
            button.state(["!disabled" if allowed else "disabled"])

        for button in (self.project_button, self.task_button):
            allow(button, not self.blocked)
        for target, button in self.buttons.items():
            allow(button, not self.blocked and bool(shown.task) and target in TRANSITIONS[shown.task.status])
        allow(self.settle_button, bool(self.blocked))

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
        """Only reads. Opening a card never changes or starts a task.

        Tk also calls this after each redraw. The report about the action that led to it stays on the screen.
        """
        if not self.locked:
            self.wanted = self.selected(self.projects), self.selected(self.tasks)
            self.reload()

    def refresh(self) -> None:
        if self.busy:
            return
        if not (self.locked and self.report.saved is not None):  # an outcome that has not been shown properly stays
            self.forget()
            self.report = Report.plain("Экран обновлён.")
        self.reload()

    def settle(self) -> None:
        """The user wants to know how an operation of another window or an earlier run ended. reload() closes it."""
        if self.locked or not self.blocked:
            return self.refuse()
        self.store.adopt(self.blocked)
        self.forget()
        self.following = True
        self.reload()

    def write(self, action: Callable[[], object], inputs: tuple[Input, ...] = ()) -> None:
        """The only way from the window to a change of the database.

        The lock is set before the write, so nothing that Tk calls meanwhile can start another one. The buttons are
        disabled too, but only as a hint. What happened is read from store.recent, never guessed from an exception.
        """
        if self.locked or self.blocked:
            return self.refuse()
        self.locked, self.busy, self.following, self.inputs = True, True, True, inputs
        self.store.forget_settled()
        self.forget()
        try:
            action()
        except Exception as error:
            log(error)
            self.trouble = describe(error)
        finally:
            self.busy = False
            self.own = dict(self.store.recent)
            self.report = compose([*self.own.values()], [], self.trouble)
        self.reload()

    def refuse(self) -> None:
        try:
            if self.blocked and not self.locked:
                self.say(f"ОШИБКА: ничего не сделано.\n{tell(self.blocked, False)[0]}", False)
            elif self.report.saved:
                self.say(f"{self.report.text}\nПовтор отклонён, ничего не сделано: экран ещё не обновлён. "
                         "Нажмите «Обновить».", False)
            else:
                self.say("ОШИБКА: ничего не сделано, экран не обновлён. Сначала нажмите «Обновить».", False)
        except Exception as error:
            if self.locked:
                return log(error)
            self.fail(error)  # an incomplete message is no better than an incomplete report

    def create_project(self) -> None:
        name = self.project_name.get()
        self.write(lambda: self.store.create_project(name),
                   (Input(self.project_name.get, lambda: self.project_name.set(""), name),))

    def create_task(self) -> None:
        project_id = self.wanted[0]
        title, description = self.task_title.get(), self.read_description()

        def action() -> None:
            if project_id is None:
                raise ValueError("сначала выберите или создайте проект")
            self.store.create_task(project_id, title, description)

        self.write(action, (Input(self.task_title.get, lambda: self.task_title.set(""), title),
                            Input(self.read_description, lambda: self.description.delete("1.0", "end"), description)))

    def read_description(self) -> str:
        return self.description.get("1.0", "end-1c")

    def act(self, action: Callable[[int], Task]) -> None:
        """Do one action on the task that the card shows."""
        shown = self.task
        if self.locked or self.blocked or shown:
            self.write(lambda: action(shown.id))

    def close(self) -> None:
        self.store.close()
        self.root.destroy()


class AfterMigration(ValueError):
    """An error after a migration that made a copy. Its text must say where the copy is."""


def migration_text(path: Path, done: Migration) -> str:
    """The copy is never just called verified: the user also needs to know what it is now."""
    copy = (COPY if done.publication is Publication.CONFIRMED else COPY_UNCERTAIN).format(
        done=done, checked="Проверена до обновления." if done.verified else "Проверку НЕ прошла.")
    problems = "; ".join(done.problems) or "нет"
    if done.outcome is Outcome.SUCCESS:
        text = MIGRATED.format(*done.counts, copy=copy)
        return text + CLOSE_FAILED.format(problems=problems) if done.problems else text
    return (MIGRATION_FAILED if done.outcome is Outcome.FAILED else MIGRATION_UNKNOWN).format(
        path=path, problems=problems, copy=copy)


def finish_migration(root: tk.Tk, path: Path, done: Migration) -> Store | None:
    text, fine = migration_text(path, done), done.outcome is Outcome.SUCCESS and not done.problems
    try:
        (messagebox.showinfo if fine else messagebox.showwarning)("ATM", text, parent=root)
        return Store(path) if fine else None
    except BaseException as error:  # Ctrl+C too: the program ends, but not without this text
        log(error)
        raise AfterMigration(f"{text}\n\nПосле этого произошла ошибка: {describe(error)}") from error


def open_store(root: tk.Tk, path: Path) -> Store | None:
    """None if there is nothing to open in this run, and the user has been told why."""
    if not exists(path):
        names = create_database(path)
        text = CREATED_BESIDE if names else CREATED
        (messagebox.showwarning if names else messagebox.showinfo)(
            "ATM", text.format(path=path, names=", ".join(names)), parent=root)
        return None
    try:
        return Store(path)
    except NeedsMigration:
        names = ", ".join(old_copies(path))
        question = MIGRATE.format(path=path, copies=COPIES.format(names=names) if names else "")
        if not messagebox.askyesno("ATM", question, icon="warning", default="no", parent=root):
            return None
        return finish_migration(root, path, migrate_database(path))
    except NeedsRecovery as found:
        names = ", ".join(found.names)
        why = (f"Рядом с базой есть {names}. Обычно они остаются после сбоя во время записи." if names
               else "Другая программа перевела базу в режим WAL, ATM в нём не работает.")
    if messagebox.askyesno("ATM", RECOVER.format(path=path, found=why), icon="warning", default="no", parent=root):
        messagebox.showinfo("ATM", RECOVERED.format(new=recover_database(path)), parent=root)
    return None


def report_refusal(root: tk.Tk, path: Path, error: Exception) -> None:
    """The last words of a start that has failed. What became of a migration must not get lost with the dialog."""
    text = f"Не удалось открыть базу данных:\n{path}\n\n{describe(error)}"
    with contextlib.suppress(Exception):  # there may be no console, and the dialog may fail as well
        print(text, file=sys.stderr)
    try:
        messagebox.showerror("ATM", text, parent=root)
    except BaseException as problem:
        log(problem)
        if isinstance(error, AfterMigration):
            with contextlib.suppress(Exception):
                write_notice(path.parent, os.stat(path.parent), text)
    finally:
        with contextlib.suppress(Exception):
            root.destroy()


def main() -> None:
    parser = argparse.ArgumentParser(prog="atm_app", description="ATM: local application, simulation only.")
    parser.add_argument("database", type=Path, nargs="?", default=DEFAULT_DATABASE,
                        help="database file; if missing, it is created and the next run opens it "
                             "(default: data/atm.db in the application folder)")
    path = parser.parse_args().database.resolve()
    root = tk.Tk()
    root.withdraw()
    try:
        if path == DEFAULT_DATABASE:
            path.parent.mkdir(mode=0o755, exist_ok=True)
        store = open_store(root, path)
    except Exception as error:
        report_refusal(root, path, error)
        raise SystemExit(1)
    if store is None:
        return root.destroy()
    App(root, Service(store), path)
    root.deiconify()
    root.mainloop()


if __name__ == "__main__":
    main()
