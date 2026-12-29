"""SQLite storage. A task change and its history event are always written in one transaction.

SQLite never touches the path of a database in the run that creates it, and it opens an existing database only after
ATM has recognized the file itself. A program that ignores locks can still interfere between the last check and the
moment when SQLite reads the files. Nothing here prevents that; the README tells the user about it.
"""
import contextlib
import ctypes
import os
import secrets
import sqlite3
import stat
import sys
import tempfile
import time
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import BinaryIO

from .model import SIMULATED, TRANSITIONS, Event, InvalidTransition, Project, Snapshot, Status, Task

APPLICATION_ID = 0x41544D50  # "ATMP": differs from the prototype, so neither can open the other's file
SCHEMA_VERSION = 1
SIDECARS = ("-journal", "-wal", "-shm")  # files that SQLite keeps next to a database
SIDECAR_WAIT = 5.0  # seconds; another ATM window has a journal for a moment during each write
HEADER = 100  # bytes
JOURNAL_MAGIC = bytes.fromhex("d9d505f920a163d7")
WAL_MAGIC = (0x377F0682, 0x377F0683)
SCHEMA = (
    """CREATE TABLE projects(
        id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL)""",
    f"""CREATE TABLE tasks(
        id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id),
        title TEXT NOT NULL, description TEXT NOT NULL, assignee TEXT, status TEXT NOT NULL,
        result TEXT, error TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
        CHECK (status IN ({", ".join(f"'{status.value}'" for status in Status)})),
        CHECK ((status = 'created') = (assignee IS NULL)),
        CHECK ((status = 'completed') = (result IS NOT NULL)),
        CHECK ((status = 'failed') = (error IS NOT NULL)),
        CHECK (result IS NULL OR substr(result, 1, {len(SIMULATED)}) = '{SIMULATED}'))""",
    """CREATE TABLE events(
        id INTEGER PRIMARY KEY, task_id INTEGER NOT NULL REFERENCES tasks(id), at TEXT NOT NULL,
        from_status TEXT, to_status TEXT NOT NULL, note TEXT NOT NULL)""",
    "CREATE TRIGGER events_no_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT, 'events are append-only'); END",
    "CREATE TRIGGER events_no_delete BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT, 'events are append-only'); END",
    # INSERT OR REPLACE removes the old row without firing the delete trigger
    """CREATE TRIGGER events_no_replace BEFORE INSERT ON events
        WHEN EXISTS (SELECT 1 FROM events WHERE id = NEW.id)
        BEGIN SELECT RAISE(ABORT, 'events are append-only'); END""",
)


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


class DamagedDatabase(ValueError):
    """The database is ATM's own, but ATM cannot have written what it contains. Nothing is repaired."""


class NeedsRecovery(Exception):
    """An ATM database that must not be opened in place: SQLite would replay or delete the files next to it."""

    def __init__(self, names: list[str]) -> None:
        super().__init__(", ".join(names) or "режим WAL")
        self.names = names


@dataclass(frozen=True)
class Recovered:
    path: Path
    projects: int
    tasks: int
    events: int


# Where a database may be

def file_system(folder: Path) -> str:
    """The file system if ATM has been tested on it, otherwise a description for the refusal."""
    if sys.platform == "win32":
        return windows_file_system(folder)
    if sys.platform == "linux":
        device = os.stat(folder).st_dev
        number = f"{os.major(device)}:{os.minor(device)}"
        for line in Path("/proc/self/mountinfo").read_text(encoding="utf-8", errors="replace").splitlines():
            mount, _, source = line.partition(" - ")
            if mount.split()[2] == number:
                return source.split()[0]
        return "неизвестный"
    return sys.platform


def windows_file_system(folder: Path) -> str:
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    volume, name = ctypes.create_unicode_buffer(32768), ctypes.create_unicode_buffer(261)
    if not kernel.GetVolumePathNameW(ctypes.c_wchar_p(str(folder)), volume, len(volume)):
        raise ctypes.WinError(ctypes.get_last_error())
    kind = kernel.GetDriveTypeW(volume)
    if kind != 3:  # DRIVE_FIXED
        return {2: "съёмный", 4: "сетевой", 5: "CD-ROM", 6: "RAM-диск"}.get(kind, "неизвестный")
    if not kernel.GetVolumeInformationW(volume, None, 0, None, None, None, name, len(name)):
        raise ctypes.WinError(ctypes.get_last_error())
    return name.value


def check_place(folder: Path) -> None:
    folder_stat = os.stat(folder)  # a missing folder is reported as such
    try:
        kind = file_system(folder)
    except Exception as error:
        kind = f"определить не удалось ({error})"
    if kind != {"win32": "NTFS", "linux": "ext4"}.get(sys.platform):
        raise ValueError("ATM работает только с локальными дисками NTFS (Windows) и ext4 (Linux). "
                         f"Этот диск: {kind}. База не открыта и не создана")
    if sys.platform == "linux" and (folder_stat.st_uid != os.geteuid() or folder_stat.st_mode & 0o022):
        raise ValueError(f"папка {folder} должна принадлежать вам и не быть доступной на запись другим пользователям. "
                         "База не открыта и не создана")


# What lies on the disk, read without SQLite

def exists(path: Path) -> bool:
    try:
        os.lstat(path)
    except FileNotFoundError:
        return False
    except PermissionError:  # Windows says this about a file that is just being deleted
        return True
    return True


def sidecars(path: Path) -> list[str]:
    return [name for name in (path.name + suffix for suffix in SIDECARS) if exists(path.with_name(name))]


def open_file(path: Path) -> BinaryIO:
    """Only a regular file: opening a named pipe would wait forever."""
    if not stat.S_ISREG(os.stat(path).st_mode):
        raise ValueError(f"это не обычный файл: {path}")
    return open(path, "rb", buffering=0)


def number(data: bytes, offset: int, size: int = 4) -> int:
    return int.from_bytes(data[offset:offset + size], "big")


def page_size(header: bytes) -> int:
    size = number(header, 16, 2)
    return 65536 if size == 1 else size


def identify(header: bytes, path: Path) -> None:
    """Refuse a file that does not carry ATM's mark. The mark can be copied: it is a label, not a protection."""
    if not header:
        raise ValueError(f"файл базы пуст: {path}. Если в нём были проекты, они могли быть потеряны: поищите копию. "
                         "ATM файл не изменил. Чтобы начать заново, переименуйте его или укажите другой путь")
    if (len(header) != HEADER or header[:16] != b"SQLite format 3\0" or page_size(header) not in
            (512, 1024, 2048, 4096, 8192, 16384, 32768, 65536) or header[18:20] not in (b"\1\1", b"\2\2")
            or number(header, 68) != APPLICATION_ID or number(header, 60) != SCHEMA_VERSION):
        raise ValueError(f"это не база ATM или её версия не поддерживается: {path}. ATM файл не изменил")


def is_wal(header: bytes) -> bool:
    return header[18] == 2


def is_complete(header: bytes, size: int) -> bool:
    pages = number(header, 28) if number(header, 24) == number(header, 92) else 1  # SQLite's own rule of validity
    return size % page_size(header) == 0 and size >= max(pages, 1) * page_size(header)


def truncated(path: Path) -> ValueError:
    return ValueError(f"файл базы обрезан или повреждён: {path}. ATM файл не изменил")


def check_new(header: bytes, names: list[str]) -> None:
    if names and not number(header, 24):  # SQLite has never written to this database, so it left no journal either
        raise ValueError(f"в этой базе ещё нет данных, но рядом есть {', '.join(names)}. ATM не открыл её, чтобы "
                         "не повредить этот файл. Сохраните его копию и проверьте или укажите другой путь")


@contextlib.contextmanager
def recognized(path: Path) -> Iterator[tuple[BinaryIO, bytes, list[str]]]:
    """Open the file for reading, check that it is an ATM database and list the files next to it.

    A journal of a write in another window disappears by itself, so files are waited out before they are reported.
    """
    deadline = time.monotonic() + SIDECAR_WAIT
    while True:
        with open_file(path) as file:
            header = file.read(HEADER)
            identify(header, path)
            complete = is_complete(header, os.fstat(file.fileno()).st_size)
            names = sidecars(path)
            if not names and not complete:
                raise truncated(path)
            if not names or time.monotonic() >= deadline:
                check_new(header, names)
                yield file, header, names
                return
        time.sleep(0.02)


def is_same(path: Path, file: BinaryIO, header: bytes) -> bool:
    """Whether the path still leads to the file that was checked, and nothing has appeared next to it."""
    try:
        if not os.path.samestat(os.stat(path), os.fstat(file.fileno())):
            return False
    except FileNotFoundError:
        return False
    file.seek(0)
    return file.read(HEADER) == header and not sidecars(path)


# Creating and recovering. Both only ever write to new files of their own

def publish(path: Path, image: bytes) -> None:
    """Give a complete new file its name in one step. An existing file is never replaced, whoever made it."""
    temporary = path.with_name(f".atm-new-{secrets.token_hex(8)}")
    file = open(temporary, "xb")
    try:
        with file:
            file.write(image)
            file.flush()
            os.fsync(file.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError:
            raise ValueError(f"файл {path} только что создала другая программа или другое окно ATM. "
                             "ATM его не изменил. Проверьте, что это за файл, и запустите ATM ещё раз") from None
        except OSError as error:
            raise ValueError(f"не удалось создать {path}: на этом диске не работают жёсткие ссылки: {error}") from error
    finally:
        with contextlib.suppress(OSError):  # a leftover second name is harmless and explained in the README
            temporary.unlink()


def create_database(path: Path) -> list[str]:
    """Make a new database file without letting SQLite see its path. The next run opens it.

    Returns the names of files that another program has put next to it meanwhile.
    """
    path = path.resolve()
    check_place(path.parent)
    names = sidecars(path)
    if names:
        raise ValueError(f"файл базы не найден, но рядом есть {', '.join(names)}. Новая база не создана, файлы "
                         "не изменены. Сохраните их копии и проверьте, не осталось ли в них нужных данных")
    memory = sqlite3.connect(":memory:", isolation_level=None)
    try:
        for statement in (f"PRAGMA application_id = {APPLICATION_ID}", f"PRAGMA user_version = {SCHEMA_VERSION}",
                          *SCHEMA):
            memory.execute(statement)
        image = memory.serialize()
    finally:
        memory.close()
    publish(path, image)
    return sidecars(path)


def read_all(path: Path) -> dict[str, bytes]:
    found = {}
    for suffix in ("", *SIDECARS):
        each = path.with_name(path.name + suffix)
        if not suffix or exists(each):
            with open_file(each) as file:
                found[suffix] = file.readall()
    return found


def check_sidecars(files: dict[str, bytes]) -> None:
    """Refuse files that SQLite would not have left next to this database, as far as that can be seen."""
    header, journal, wal = files[""][:HEADER], files.get("-journal", b""), files.get("-wal", b"")
    # SQLite ignores a journal that is empty or starts with zero
    if journal[:1] not in (b"", b"\0") and not journal.startswith(JOURNAL_MAGIC):
        raise ValueError("файл -journal рядом с базой не похож на журнал SQLite")
    if journal.endswith(JOURNAL_MAGIC):
        raise ValueError("журнал рядом с базой ссылается на другой файл")
    if wal and not is_wal(header):
        raise ValueError("рядом есть файл -wal, но эта база его не использует")
    if wal and (len(wal) < 32 or number(wal, 0) not in WAL_MAGIC or number(wal, 8) != page_size(header)):
        raise ValueError("файл -wal рядом с базой не похож на журнал SQLite")


def recover_database(path: Path) -> Recovered:
    """Let SQLite recover a private copy and save the result as a new file. The original files are only read."""
    path = path.resolve()
    check_place(path.parent)
    files = read_all(path)
    header = files[""][:HEADER]
    identify(header, path)
    check_new(header, [path.name + suffix for suffix in files if suffix])
    if not is_complete(header, len(files[""])):
        raise truncated(path)
    if read_all(path) != files:
        raise ValueError("во время проверки другая программа изменила базу или файл рядом с ней")
    check_sidecars(files)
    with tempfile.TemporaryDirectory(prefix="atm-recovery-") as folder:
        copy = Path(folder) / "copy.db"
        for suffix, data in files.items():
            if suffix != "-shm":  # SQLite builds it again from the -wal file
                copy.with_name(copy.name + suffix).write_bytes(data)
        db = connect(copy)
        try:
            db.execute("BEGIN")
            check_database(db)
            counts = [db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
                      for table in ("projects", "tasks", "events")]
            db.execute("COMMIT")
            db.execute("PRAGMA journal_mode = DELETE")
        finally:
            db.close()
        image = copy.read_bytes()
    before, after = number(header, 24), number(image, 24)
    if is_wal(image) or not (after >= before if is_wal(header) else before - 1 <= after <= before):
        raise ValueError(f"файл рядом с базой, вероятно, относится к другой базе: счётчик изменений был {before}, "
                         f"а стал {after}")
    result = path.with_name(f"{path.stem}-restored-{datetime.now():%Y%m%d-%H%M%S}.db")
    publish(result, image)
    return Recovered(result, *counts)


# Checking the contents

def check_history(task: Task, events: list[Event]) -> None:
    """Refuse a history that Store cannot have written.

    Event ids are numbered across the whole database, so gaps inside one task are normal. Times are not compared
    with each other, because the computer's clock may be set back.
    """
    previous = None
    for event in events:
        if previous is None:
            follows = event.from_status is None and event.to_status is Status.CREATED
        else:
            follows = event.from_status is previous.to_status and event.to_status in TRANSITIONS[previous.to_status]
        if not follows:
            before = event.from_status.value if event.from_status else "нет"
            raise damaged(task.id, event.id, f"недопустимый переход: {before} -> {event.to_status.value}")
        previous = event
    if previous is None:
        raise damaged(task.id, None, "нет ни одного события")
    if previous.to_status is not task.status:
        raise damaged(task.id, previous.id,
                      f"последнее событие {previous.to_status.value}, а задача {task.status.value}")
    if (task.created_at, task.updated_at) != (events[0].at, previous.at):
        raise damaged(task.id, previous.id, "время задачи расходится с историей")


def damaged(task_id: object, event_id: object, problem: str) -> DamagedDatabase:
    return broken(f"задача #{task_id}" + (f", событие #{event_id}" if event_id is not None else ""), problem)


def broken(place: str, problem: str) -> DamagedDatabase:
    return DamagedDatabase(f"история или данные ATM повреждены: {place}: {problem}")


def check_text(row: sqlite3.Row, *names: str, optional: tuple[str, ...] = ()) -> None:
    """SQLite lets a TEXT column hold bytes, and the window cannot show them."""
    for name in names + optional:
        if not isinstance(row[name], str) and not (name in optional and row[name] is None):
            raise ValueError(f"в поле {name} не текст")


def read_status(value: str) -> Status:
    try:
        return Status(value)
    except ValueError:
        raise ValueError(f"неизвестное состояние {value!r}") from None


def read_project(row: sqlite3.Row) -> Project:
    try:
        check_text(row, "name", "created_at")
    except ValueError as error:
        raise broken(f"проект #{row['id']}", str(error)) from error
    return Project(**row)


def read_task(row: sqlite3.Row) -> Task:
    try:
        check_text(row, "title", "description", "status", "created_at", "updated_at",
                   optional=("assignee", "result", "error"))
        return Task(**{**dict(row), "status": read_status(row["status"])})
    except ValueError as error:
        raise damaged(row["id"], None, str(error)) from error


def read_event(row: sqlite3.Row) -> Event:
    try:
        check_text(row, "at", "to_status", "note", optional=("from_status",))
        if datetime.fromisoformat(row["at"]).utcoffset() != timedelta(0):
            raise ValueError(f"время не в UTC: {row['at']}")
        return Event(row["id"], row["task_id"], row["at"],
                     None if row["from_status"] is None else read_status(row["from_status"]),
                     read_status(row["to_status"]), row["note"])
    except ValueError as error:
        raise damaged(row["task_id"], row["id"], str(error)) from error


def check_database(db: sqlite3.Connection) -> None:
    """The whole database, inside the caller's transaction. Records come first, because their errors name a place."""
    if db.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID:
        raise ValueError("это не база ATM")
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version != SCHEMA_VERSION:
        raise ValueError(f"неподдерживаемая версия базы ATM: {version}")
    found = {row[0] for row in db.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL")}
    if found != set(SCHEMA):
        raise DamagedDatabase("структура базы ATM изменена или неполна")
    for row in db.execute("SELECT * FROM projects ORDER BY id"):
        read_project(row)
    tasks = [read_task(row) for row in db.execute("SELECT * FROM tasks ORDER BY id")]
    histories: dict[int, list[Event]] = {}
    for row in db.execute("SELECT * FROM events ORDER BY id"):
        histories.setdefault(row["task_id"], []).append(read_event(row))
    # Writers take turns, a rollback frees its number and nothing is ever deleted, so ids run from 1 without gaps
    count, first, last = db.execute("SELECT count(*), min(id), max(id) FROM events").fetchone()
    if count and (first, last) != (1, count):
        raise broken("общая история", f"событий {count}, а их номера идут от {first} до {last}")
    for task in tasks:
        check_history(task, histories.get(task.id, []))
    problem = db.execute("PRAGMA integrity_check(1)").fetchone()[0]
    if problem != "ok":
        raise DamagedDatabase(f"база ATM повреждена: {problem}")
    if db.execute("PRAGMA foreign_key_check").fetchone():
        raise DamagedDatabase("база ATM повреждена: запись ссылается на отсутствующую")


def connect(path: Path) -> sqlite3.Connection:
    """Open an existing file. SQLite looks at the files next to it only when the first statement runs."""
    db = sqlite3.connect(f"{path.as_uri()}?mode=rw", uri=True, isolation_level=None)
    db.row_factory = sqlite3.Row
    return db


class Store:
    def __init__(self, path: Path) -> None:
        """Open an existing ATM database, or raise without letting SQLite process it."""
        self._path = path = path.resolve()
        check_place(path.parent)
        with recognized(path) as (file, header, names):
            if names or is_wal(header):
                raise NeedsRecovery(names)
            self._db = connect(path)
            try:
                if not is_same(path, file, header):
                    raise ValueError("во время проверки другая программа изменила базу или файл рядом с ней. "
                                     "ATM базу не открыл")
                self._file = os.fstat(file.fileno())
            except BaseException:
                self._db.close()
                raise
        # Our own descriptor is closed by now: on Linux closing it later would drop the locks of SQLite
        try:
            self._db.execute("PRAGMA foreign_keys = ON")
            with self._transaction("DEFERRED"):
                pass
        except BaseException:
            self._db.close()
            raise

    def _check_files(self) -> None:
        """Before every transaction, because SQLite looks for a journal to replay each time, not only at the start."""
        with recognized(self._path) as (file, header, names):
            if names or is_wal(header):
                raise ValueError(f"рядом с базой появились файлы другой программы или остатки сбоя: "
                                 f"{', '.join(names) or 'режим WAL'}. ATM ничего не изменил. Закройте другие "
                                 "программы, которые используют базу, и запустите ATM снова")
            if not os.path.samestat(os.fstat(file.fileno()), self._file):
                raise ValueError("файл базы заменён другим. ATM ничего не изменил. Запустите ATM снова")

    def close(self) -> None:
        self._db.close()

    @contextlib.contextmanager
    def _transaction(self, mode: str = "IMMEDIATE") -> Iterator[None]:
        """IMMEDIATE for writing. DEFERRED for reading: every read inside sees the same state of the database.

        Either way the whole database is checked first, in the same transaction, so nothing can change in between.
        """
        self._check_files()
        self._db.execute(f"BEGIN {mode}")
        committing = False
        try:
            check_database(self._db)
            yield
            committing = True
            self._db.execute("COMMIT")
        except BaseException as error:
            if self._db.in_transaction:
                self._db.execute("ROLLBACK")
            elif committing and mode == "IMMEDIATE":
                error.add_note("неизвестно, сохранено ли действие")
            raise

    # Each writing method reads its return value before COMMIT and reads nothing after it.
    # So an exception from it means that nothing was saved, and a return means that everything was. The one case that
    # SQLite leaves open, an error of COMMIT itself that has ended the transaction, carries a note.

    def create_project(self, name: str) -> Project:
        name = " ".join(name.split())
        if not name:
            raise ValueError("введите название проекта")
        with self._transaction():
            if self._db.execute("SELECT 1 FROM projects WHERE name = ?", (name,)).fetchone():
                raise ValueError(f"проект «{name}» уже есть")
            new = self._db.execute("INSERT INTO projects(name, created_at) VALUES(?, ?)", (name, now())).lastrowid
            project = Project(**self._db.execute("SELECT * FROM projects WHERE id = ?", (new,)).fetchone())
        return project

    def projects(self) -> list[Project]:
        return [read_project(row) for row in self._db.execute("SELECT * FROM projects ORDER BY id")]

    def create_task(self, project_id: int, title: str, description: str) -> Task:
        title = " ".join(title.split())
        if not title:
            raise ValueError("введите название задачи")
        moment = now()
        with self._transaction():
            new = self._db.execute(
                "INSERT INTO tasks(project_id, title, description, status, created_at, updated_at)"
                " VALUES(?, ?, ?, ?, ?, ?)",
                (project_id, title, description.strip(), Status.CREATED.value, moment, moment)).lastrowid
            self._add_event(new, moment, None, Status.CREATED, "Задача создана")
            task = self.task(new)
        return task

    def change(self, task_id: int, to: Status, note: str, *, assignee: str | None = None, result: str | None = None,
               error: str | None = None) -> Task:
        """Move a task to another status and record the event. The current status is read inside the transaction."""
        with self._transaction():
            current = self.task(task_id).status
            if to not in TRANSITIONS[current]:
                raise InvalidTransition(f"переход {current.value} -> {to.value} невозможен")
            moment = now()
            self._db.execute(
                "UPDATE tasks SET status = ?, assignee = coalesce(?, assignee), result = ?, error = ?, updated_at = ?"
                " WHERE id = ?", (to.value, assignee, result, error, moment, task_id))
            self._add_event(task_id, moment, current, to, note)
            task = self.task(task_id)
        return task

    def _add_event(self, task_id: int, at: str, before: Status | None, after: Status, note: str) -> None:
        self._db.execute("INSERT INTO events(task_id, at, from_status, to_status, note) VALUES(?, ?, ?, ?, ?)",
                         (task_id, at, before.value if before else None, after.value, note))

    def task(self, task_id: int) -> Task:
        row = self._db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if row is None:
            raise LookupError(f"нет задачи {task_id}")
        return read_task(row)

    def tasks(self, project_id: int) -> list[Task]:
        return [read_task(row) for row in
                self._db.execute("SELECT * FROM tasks WHERE project_id = ? ORDER BY id", (project_id,))]

    def events(self, task_id: int) -> list[Event]:
        return [read_event(row) for row in
                self._db.execute("SELECT * FROM events WHERE task_id = ? ORDER BY id", (task_id,))]

    def snapshot(self, project_id: int | None = None, task_id: int | None = None) -> Snapshot:
        """Everything the window shows, read in one transaction so that its parts always agree."""
        with self._transaction("DEFERRED"):
            projects = self.projects()
            project = next((each for each in projects if each.id == project_id), None)
            tasks = self.tasks(project.id) if project else []
            task = next((each for each in tasks if each.id == task_id), None)
            events = self.events(task.id) if task else []
        return Snapshot(projects, project, tasks, task, events)
