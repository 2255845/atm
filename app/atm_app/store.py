"""SQLite storage. A task change and its history event are always written in one transaction.

Every change takes two transactions. The first records an intent under a random token. The second makes the change and
marks the intent as applied. If anything goes wrong, a third one, the fence, marks the intent as abandoned unless it has
been applied. All three take the write lock, so after the fence the change cannot be committed any more, however late
it comes. That is what makes "saved" and "not saved" exact, also after a restart.

The triggers of the database ask two functions about each row: atm_writer before it is written and atm_row afterwards.
Only a Store registers them, on its own connection, and they know only the one row that the store has announced, with
every column. So a mistake in this file is refused, and so is a window of an older ATM that is still open: it cannot
get a function that its own code does not register. A later ATM that changes what is written must again ask for
something that this one does not have: a new version of the database and another name of the function.

SQLite never touches the path of a database in the run that creates it, and it opens an existing database only after
ATM has recognized the file itself. A program that ignores locks can still interfere between the last check and the
moment when SQLite reads the files. Nothing here prevents that; the README tells the user about it.
"""
import contextlib
import ctypes
import io
import os
import re
import secrets
import sqlite3
import stat
import sys
import tempfile
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import BinaryIO, TypeVar

from .model import (RESULTS, SIMULATED, TRANSITIONS, Change, Event, InvalidTransition, Kind, Operation, Phase, Project,
                    Snapshot, State, Status, Task)
from .presenter import Presenter, Surface, safe

T = TypeVar("T")
Row = tuple[str | int | None, ...]

APPLICATION_ID = 0x41544D50  # "ATMP": differs from the prototype, so neither can open the other's file
SCHEMA_VERSION = 3  # the comment above tells when it has to change
NOTICE = "atm-notice-"  # these names belong to ATM's notices, so a new database cannot take one
NOTICE_ATTEMPTS = 3
SIDECARS = ("-journal", "-wal", "-shm")  # files that SQLite keeps next to a database
SIDECAR_WAIT = 5.0  # seconds; another ATM window has a journal for a moment during each write
HEADER = 100  # bytes
JOURNAL_MAGIC = bytes.fromhex("d9d505f920a163d7")
WAL_MAGIC = (0x377F0682, 0x377F0683)
SUBJECT = 80  # characters
# What a short description must not contain: control, invisible and direction characters, and every space but one. The
# list is fixed. Python's own knowledge of characters differs between versions, and stored descriptions are compared
UNSAFE = re.compile("[\x00-\x20\x7f-\xa0\xad\u061c\u1680\u180e\u2000-\u200f\u2028-\u202f\u205f-\u206f\u3000\ufeff"
                    "\ufff9-\ufffb\ud800-\udfff]+")
TOKEN = re.compile("[0-9a-f]{32}")
TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{6}\+00:00")  # as now() writes it
SCHEMA_V1 = (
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


def values(members: type[Kind] | type[State]) -> str:
    return ", ".join(f"'{each.value}'" for each in members)


RESULT_PAIRS = ", ".join(f"'{kind.value} {status.value}'" for kind in Kind for status in Status
                         if status in RESULTS[kind])
BASELINE = """CREATE TABLE baseline(
        id INTEGER PRIMARY KEY CHECK (id = 1), projects INTEGER NOT NULL, tasks INTEGER NOT NULL,
        events INTEGER NOT NULL)"""
OPERATIONS = (
    f"""CREATE TABLE operations(
        id INTEGER PRIMARY KEY, token TEXT NOT NULL UNIQUE, kind TEXT NOT NULL, subject TEXT NOT NULL,
        state TEXT NOT NULL, project_id INTEGER REFERENCES projects(id), task_id INTEGER REFERENCES tasks(id),
        event_id INTEGER UNIQUE REFERENCES events(id), acknowledged INTEGER NOT NULL DEFAULT 0,
        CHECK (length(token) = 32 AND token NOT GLOB '*[^0-9a-f]*'),
        CHECK (kind IN ({values(Kind)})),
        CHECK (state IN ({values(State)})),
        CHECK (length(subject) <= {SUBJECT}),
        CHECK ((project_id IS NULL) = (kind = 'project' AND state <> 'applied')),
        CHECK ((task_id IS NULL) = (kind = 'project' OR (kind = 'task' AND state <> 'applied'))),
        CHECK ((event_id IS NULL) = (kind = 'project' OR state <> 'applied')),
        CHECK (acknowledged IN (0, 1) AND NOT (acknowledged = 1 AND state = 'intent')))""",
    "CREATE UNIQUE INDEX operations_one_intent ON operations(state) WHERE state = 'intent'",
    "CREATE UNIQUE INDEX operations_new_project ON operations(project_id) WHERE kind = 'project' AND state = 'applied'",
    "CREATE UNIQUE INDEX operations_new_task ON operations(task_id) WHERE kind = 'task' AND state = 'applied'",
    BASELINE,  # its only row is written before the next statement
    *(f"""CREATE TRIGGER baseline_no_{action.lower()} BEFORE {action} ON baseline
        BEGIN SELECT RAISE(ABORT, 'the baseline is written once'); END""" for action in ("INSERT", "UPDATE", "DELETE")),
    # The second condition is for INSERT OR REPLACE, which would remove the older row without firing a trigger
    """CREATE TRIGGER operations_begin BEFORE INSERT ON operations
        WHEN NEW.state <> 'intent' OR EXISTS (SELECT 1 FROM operations
            WHERE state = 'intent' OR id = NEW.id OR token = NEW.token)
        BEGIN SELECT RAISE(ABORT, 'an operation begins as the only intent'); END""",
    """CREATE TRIGGER operations_end BEFORE UPDATE ON operations
        WHEN NEW.id <> OLD.id OR NEW.token <> OLD.token OR NEW.kind <> OLD.kind OR NEW.subject <> OLD.subject
            OR NEW.acknowledged < OLD.acknowledged
            OR (OLD.state = 'intent' AND NEW.state = 'intent')
            OR (OLD.state <> 'intent' AND (NEW.state <> OLD.state OR NEW.project_id IS NOT OLD.project_id
                OR NEW.task_id IS NOT OLD.task_id OR NEW.event_id IS NOT OLD.event_id))
            OR (OLD.project_id IS NOT NULL AND NEW.project_id IS NOT OLD.project_id)
            OR (OLD.task_id IS NOT NULL AND NEW.task_id IS NOT OLD.task_id)
            OR EXISTS (SELECT 1 FROM operations WHERE event_id = NEW.event_id AND id <> OLD.id)
        BEGIN SELECT RAISE(ABORT, 'an operation ends once and keeps its result'); END""",
    """CREATE TRIGGER operations_no_delete BEFORE DELETE ON operations
        BEGIN SELECT RAISE(ABORT, 'operations are kept'); END""",
    # Who may write. A connection without atm_writer cannot even compile a statement that would run one of these. With
    # it, the row must be the one that the store has announced, and its token must belong to the open intent
    """CREATE TRIGGER projects_insert_authorized BEFORE INSERT ON projects
        WHEN EXISTS (SELECT 1 FROM projects WHERE id = NEW.id OR name = NEW.name)
            OR atm_writer('project', NEW.name) IS NOT
                (SELECT token FROM operations WHERE state = 'intent' AND kind = 'project')
        BEGIN SELECT RAISE(ABORT, 'not the change of the open operation'); END""",
    """CREATE TRIGGER tasks_insert_authorized BEFORE INSERT ON tasks
        WHEN EXISTS (SELECT 1 FROM tasks WHERE id = NEW.id) OR NEW.status <> 'created'
            OR atm_writer('task', NEW.project_id, NEW.title, NEW.description) IS NOT
                (SELECT token FROM operations WHERE state = 'intent' AND kind = 'task' AND project_id = NEW.project_id)
        BEGIN SELECT RAISE(ABORT, 'not the change of the open operation'); END""",
    f"""CREATE TRIGGER tasks_update_authorized BEFORE UPDATE ON tasks
        WHEN NEW.id <> OLD.id OR NEW.project_id <> OLD.project_id OR NEW.title <> OLD.title
            OR NEW.description <> OLD.description OR NEW.created_at <> OLD.created_at
            OR atm_writer('status', OLD.id, OLD.status, NEW.status) IS NOT
                (SELECT token FROM operations WHERE state = 'intent' AND task_id = OLD.id
                    AND kind || ' ' || NEW.status IN ({RESULT_PAIRS}))
        BEGIN SELECT RAISE(ABORT, 'not the change of the open operation'); END""",
    f"""CREATE TRIGGER events_insert_authorized BEFORE INSERT ON events
        WHEN atm_writer('event', NEW.task_id, NEW.from_status, NEW.to_status) IS NOT
            (SELECT token FROM operations WHERE state = 'intent' AND kind || ' ' || NEW.to_status IN ({RESULT_PAIRS})
                AND (task_id = NEW.task_id OR (kind = 'task' AND NEW.from_status IS NULL
                    AND project_id = (SELECT project_id FROM tasks WHERE id = NEW.task_id))))
        BEGIN SELECT RAISE(ABORT, 'not the change of the open operation'); END""",
    """CREATE TRIGGER operations_insert_authorized BEFORE INSERT ON operations
        WHEN atm_writer('intent', NEW.kind, NEW.subject, NEW.project_id, NEW.task_id) IS NOT NEW.token
        BEGIN SELECT RAISE(ABORT, 'not announced by this window'); END""",
    """CREATE TRIGGER operations_update_authorized BEFORE UPDATE ON operations
        WHEN atm_writer('end', NEW.state, NEW.acknowledged, NEW.project_id, NEW.task_id, NEW.event_id) IS NOT OLD.token
        BEGIN SELECT RAISE(ABORT, 'not announced by this window'); END""",
    *(f"""CREATE TRIGGER {table}_no_{action.lower()} BEFORE {action} ON {table}
        BEGIN SELECT RAISE(ABORT, 'ATM never does this'); END"""
      for table, action in (("projects", "UPDATE"), ("projects", "DELETE"), ("tasks", "DELETE"))),
)
COLUMNS = {
    "projects": ("id", "name", "created_at"),
    "tasks": ("id", "project_id", "title", "description", "assignee", "status", "result", "error", "created_at",
              "updated_at"),
    "events": ("id", "task_id", "at", "from_status", "to_status", "note"),
    "operations": ("id", "token", "kind", "subject", "state", "project_id", "task_id", "event_id", "acknowledged"),
}


def pass_columns(table: str, *rows: str) -> str:
    return ", ".join((f"'{table}'", *(f"{row}.{name}" for row in rows for name in COLUMNS[table])))


# AFTER, because only then the row has its number. Deletions need no such trigger: the ones above refuse them all
ROWS = tuple(f"""CREATE TRIGGER {table}_{action.lower()}_row AFTER {action} ON {table}
        WHEN atm_row({pass_columns(table, *rows)}) IS NOT 1
        BEGIN SELECT RAISE(ABORT, 'not the announced row'); END"""
             for table in COLUMNS for action, rows in (("INSERT", ("NEW",)), ("UPDATE", ("OLD", "NEW"))))
SCHEMA_V2 = SCHEMA_V1 + OPERATIONS
SCHEMA = SCHEMA_V2 + ROWS
SCHEMAS = {1: SCHEMA_V1, 2: SCHEMA_V2, 3: SCHEMA}
# The field of a task that a status brings with it. It is written once, together with that status
FIELDS = {Status.ASSIGNED: "assignee", Status.COMPLETED: "result", Status.FAILED: "error"}
# What each kind of operation writes when it is applied: table, and whether the row is new
WRITES = {kind: (("tasks", False), ("events", True), ("operations", False)) for kind in Kind} | {
    Kind.PROJECT: (("projects", True), ("operations", False)),
    Kind.TASK: (("tasks", True), ("events", True), ("operations", False)),
    Kind.START: (("tasks", False), ("events", True), ("operations", False), ("operations", True))}


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


class DamagedDatabase(ValueError):
    """The database is ATM's own, but ATM cannot have written what it contains. Nothing is repaired."""


class NoBaseline(DamagedDatabase):
    """Version 2 without the record that its operations are checked against. It is refused without any question."""


class NameTaken(ValueError):
    """Somebody else's file has the name, so ATM has certainly not created one there."""


class NeedsRecovery(Exception):
    """An ATM database that must not be opened in place: SQLite would replay or delete the files next to it."""

    def __init__(self, names: list[str]) -> None:
        super().__init__(", ".join(names) or "режим WAL")
        self.names = names


class NeedsMigration(Exception):
    """A database of an earlier ATM. It is not changed until the user agrees, and version 1 is not even opened."""


class OpenOperation(ValueError):
    """An earlier operation has not been settled, so nothing else may be changed."""


@dataclass(frozen=True)
class Recovered:
    path: Path
    projects: int
    tasks: int
    events: int


class Outcome(Enum):
    SUCCESS = "success"  # the file was opened again as a complete new version, and the copy is still exact
    FAILED = "failed"  # the file is byte for byte what it was
    UNKNOWN = "unknown"  # neither could be proved


class Copy(Enum):
    """The backup as it is now, compared with what the database was before the change."""
    EQUAL = "совпадает с прежней базой"
    DIFFERENT = "отличается от прежней базы"
    MISSING = "не найдена"
    UNREADABLE = "не читается"


class Publication(Enum):
    """Whether the backup got its name. Apart from that, Copy tells what can be read there now."""
    CONFIRMED = "confirmed"
    UNCERTAIN = "uncertain"  # interrupted meanwhile: something has the name, or it could not be looked up


@dataclass(frozen=True)
class Migration:
    """What became of a migration, from the moment when a backup file may exist. Its path is never left out."""
    outcome: Outcome
    backup: Path
    verified: bool  # the backup had passed its check before the change was begun
    copy: Copy
    problems: tuple[str, ...] = ()
    counts: tuple[int, ...] = ()  # projects, tasks and events, only after a success
    publication: Publication = Publication.CONFIRMED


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
            or number(header, 68) != APPLICATION_ID or number(header, 60) not in SCHEMAS):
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


# New files. Nothing here can open, follow, replace or remove a file that already exists

def create_new(folder: Path, name: str, expected: os.stat_result) -> BinaryIO:
    """Create a file in exactly this folder. FileExistsError if anything at all has the name, even a broken link."""
    if sys.platform == "win32":
        return windows_create_new(folder, name, expected)
    parent = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        if not os.path.samestat(os.fstat(parent), expected):
            raise OSError(f"папка {folder} заменена другой")
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC
        return own(os.open(name, flags, 0o600, dir_fd=parent))
    finally:
        os.close(parent)


def own(descriptor: int) -> BinaryIO:
    """Hand a descriptor over to a file object. Whoever owns it when a step fails closes it, and nobody else."""
    try:
        raw = io.FileIO(descriptor, "wb")
    except BaseException:
        os.close(descriptor)
        raise
    try:
        return io.BufferedWriter(raw)
    except BaseException:
        raw.close()
        raise


def windows_kernel() -> "ctypes.WinDLL":
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    word, text, handle = ctypes.c_uint32, ctypes.c_wchar_p, ctypes.c_void_p
    kernel.CreateFileW.argtypes, kernel.CreateFileW.restype = (text, word, word, handle, word, word, handle), handle
    kernel.GetFinalPathNameByHandleW.argtypes = handle, text, word, word
    kernel.GetFinalPathNameByHandleW.restype = word
    kernel.CloseHandle.argtypes, kernel.CloseHandle.restype = (handle,), ctypes.c_int
    return kernel


def windows_create_new(folder: Path, name: str, expected: os.stat_result) -> BinaryIO:
    import msvcrt
    kernel = windows_kernel()
    # GENERIC_WRITE and FILE_READ_ATTRIBUTES, FILE_SHARE_READ, CREATE_NEW, FILE_ATTRIBUTE_NORMAL and
    # FILE_FLAG_OPEN_REPARSE_POINT
    handle = kernel.CreateFileW(str(folder / name), 0x40000000 | 0x80, 1, None, 1, 0x80 | 0x200000, None)
    if handle is None or handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        descriptor = msvcrt.open_osfhandle(handle, os.O_WRONLY)
    except BaseException:
        kernel.CloseHandle(handle)
        raise
    file = own(descriptor)  # from here on closing the file closes the handle
    try:
        # A folder on the way may have become a link. Then the file is new but not here: it stays empty
        real = ctypes.create_unicode_buffer(32768)
        length = kernel.GetFinalPathNameByHandleW(handle, real, len(real), 0)
        if not length:
            raise ctypes.WinError(ctypes.get_last_error())
        if length >= len(real):  # then this is the size that would be needed, and the buffer holds nothing
            raise OSError(f"полный путь файла {name} слишком длинный")
        if Path(real.value).name != name or not os.path.samestat(os.stat(Path(real.value).parent), expected):
            raise OSError(f"папка {folder} заменена другой")
    except BaseException:
        file.close()
        raise
    return file


def sync_folder(folder: Path, expected: os.stat_result) -> None:
    """Ask Linux to write the new name down. Windows documents no way to do this, so nothing is claimed there."""
    if sys.platform == "linux":
        descriptor = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
        try:
            if not os.path.samestat(os.fstat(descriptor), expected):
                raise OSError(f"папка {folder} заменена другой")
            os.fsync(descriptor)
        finally:
            os.close(descriptor)


def write_notice(folder: Path, expected: os.stat_result, text: str) -> Path:
    """Returns only after every step has succeeded. A partial file is left as it is."""
    for _ in range(NOTICE_ATTEMPTS):
        name = f"{NOTICE}{secrets.token_hex(16)}.txt"
        try:
            file = create_new(folder, name, expected)
        except FileExistsError:
            continue
        with file:
            file.write(text.encode("utf-8", "backslashreplace"))
            file.flush()
            os.fsync(file.fileno())
        sync_folder(folder, expected)
        return folder / name
    raise FileExistsError(f"в папке {folder} заняты все выбранные имена")


# Creating, recovering and migrating

def publish(path: Path, image: bytes) -> None:
    """Give a complete new file its name in one step. An existing file is never replaced, whoever made it."""
    temporary = path.with_name(f".atm-new-{secrets.token_hex(8)}")
    file = create_new(path.parent, temporary.name, os.stat(path.parent))
    try:
        with file:
            file.write(image)
            file.flush()
            os.fsync(file.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError:
            raise NameTaken(f"файл {path} только что создала другая программа или другое окно ATM. "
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
    if path.name.lower().startswith(NOTICE):
        raise ValueError(f"имена {NOTICE}* заняты под уведомления ATM. Выберите другое имя базы")
    names = sidecars(path)
    if names:
        raise ValueError(f"файл базы не найден, но рядом есть {', '.join(names)}. Новая база не создана, файлы "
                         "не изменены. Сохраните их копии и проверьте, не осталось ли в них нужных данных")
    memory = sqlite3.connect(":memory:", isolation_level=None)
    try:
        for statement in (f"PRAGMA application_id = {APPLICATION_ID}", *SCHEMA_V1):
            memory.execute(statement)
        upgrade(memory, 1)
        image = memory.serialize()
    finally:
        memory.close()
    publish(path, image)
    return sidecars(path)


def upgrade(db: sqlite3.Connection, version: int) -> None:
    """Everything that is added to a database of this version. The records that it has are not touched.

    The baseline remembers which records are older than the operations and so have none.
    """
    if version < 2:
        for statement in OPERATIONS:
            db.execute(statement)
            if statement == BASELINE:
                db.execute("INSERT INTO baseline VALUES(1, ?, ?, ?)", highest(db))
    for statement in ROWS:
        db.execute(statement)
    db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


def highest(db: sqlite3.Connection) -> list[int]:
    return [db.execute(f"SELECT coalesce(max(id), 0) FROM {table}").fetchone()[0]
            for table in ("projects", "tasks", "events")]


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
    header, journal, wal = files[""][:HEADER], files.get("-journal", b""), files.get("-wal")
    # SQLite ignores a journal that is empty or starts with zero
    if journal[:1] not in (b"", b"\0") and not journal.startswith(JOURNAL_MAGIC):
        raise ValueError("файл -journal рядом с базой не похож на журнал SQLite")
    if journal.endswith(JOURNAL_MAGIC):
        raise ValueError("журнал рядом с базой ссылается на другой файл")
    if not is_wal(header):
        for suffix in ("-wal", "-shm"):  # an empty one counts too: it was not left by this database
            if suffix in files:
                raise ValueError(f"рядом есть файл {suffix}, но эта база его не использует. Перенесите его в другую "
                                 "папку, если знаете, чей он")
    # In the WAL mode an empty file means that nothing is waiting in it, and a missing one that all windows were closed
    if wal and (len(wal) < 32 or number(wal, 0) not in WAL_MAGIC or number(wal, 8) != page_size(header)):
        raise ValueError("файл -wal рядом с базой не похож на журнал SQLite")


def recover_database(path: Path) -> Recovered:
    """Let SQLite recover a private copy and save the result as a new file. The original files are only read."""
    path = path.resolve()
    check_place(path.parent)
    image, counts = recover_copy(path)
    result = path.with_name(f"{path.stem}-restored-{datetime.now():%Y%m%d-%H%M%S}.db")
    publish(result, image)
    return Recovered(result, *counts)


def needs_recovery(path: Path, header: bytes, names: list[str]) -> NeedsRecovery:
    """The error that lets the window offer a recovery, or a refusal if there must be no such offer.

    A version 2 database is offered nothing until its baseline has been checked. With files next to it, that is only
    possible on a private copy, exactly as the recovery itself would do it. If this fails for any reason, nothing is
    known about the baseline. The other versions are refused here only if their copy turns out to be such a database.
    """
    try:
        recover_copy(path)
    except NoBaseline:
        raise
    except Exception as error:
        if number(header, 60) == 2:
            raise ValueError(
                f"базу версии 2 нельзя безопасно проверить: {message(error)}. ATM ничего не изменил и не предлагает "
                "ни восстановление, ни обновление. Сохраните базу и все файлы рядом с ней, не удаляйте и не "
                "переименовывайте их") from error
    return NeedsRecovery(names)


def recover_copy(path: Path) -> tuple[bytes, list[int]]:
    """The database as SQLite recovers it, and the numbers of its records. All of it happens in a temporary folder."""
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
            counts = count_records(db)
            db.execute("COMMIT")
            db.execute("PRAGMA journal_mode = DELETE")
        finally:
            db.close()
        image = copy.read_bytes()
    before, after = number(header, 24), number(image, 24)
    if is_wal(image) or not (after >= before if is_wal(header) else before - 1 <= after <= before):
        raise ValueError(f"файл рядом с базой, вероятно, относится к другой базе: счётчик изменений был {before}, "
                         f"а стал {after}")
    return image, counts


def count_records(db: sqlite3.Connection) -> list[int]:
    return [db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] for table in ("projects", "tasks", "events")]


def message(error: BaseException) -> str:
    """One short line for the user, without what the database holds. SQLite repeats text that it could not decode."""
    text = str(error)
    if isinstance(error, sqlite3.Error) and "decode" in text:
        text = "в базе есть текст не в UTF-8"
    return f"{safe(text)[:500]}" if isinstance(error, ValueError) else f"{type(error).__name__}: {safe(text)[:500]}"


def old_copies(path: Path) -> list[str]:
    """Names of all backups in the folder, for a user whose last migration was interrupted.

    A database that was recovered since has another name than the one that its backup was made from.
    """
    return sorted(each.name for each in path.parent.iterdir()
                  if re.fullmatch(r".+-v[0-9]+-backup-[-0-9a-f]+\.db", each.name))


def verify_backup(backup: Path, folder: os.stat_result) -> None:
    """Prove that the copy can be read back as a complete ATM database."""
    sync_folder(backup.parent, folder)
    with recognized(backup) as (file, header, names):
        db = connect(backup)
        try:
            if names or not is_same(backup, file, header):
                raise ValueError("рядом с копией появились чужие файлы")
            db.execute("BEGIN")
            check_database(db)
            db.execute("COMMIT")
        finally:
            db.close()


def look_at_copy(backup: Path, image: bytes) -> Copy:
    try:
        with open_file(backup) as file:
            return Copy.EQUAL if file.readall() == image else Copy.DIFFERENT
    except FileNotFoundError:
        return Copy.MISSING
    except Exception:
        return Copy.UNREADABLE


def migrate_database(path: Path) -> Migration:
    """Bring an older database to this version, after saving a verified copy. Old rows are not touched.

    An exception means that nothing was changed and no copy exists. As soon as there may be one, whatever happens ends
    in a Migration that names it. The answer is read from the files, never from the errors, and never depends on the
    connection that made the change.
    """
    path = path.resolve()
    check_place(path.parent)
    attempt = Attempt(path)
    try:
        with recognized(path) as (file, header, names):
            if names or is_wal(header):
                raise needs_recovery(path, header, names)
            if number(header, 60) == SCHEMA_VERSION:
                raise ValueError(f"база уже новой версии: {path}")
            attempt.run(file, header)
            attempt.decide(file, header)
    except BaseException as error:
        if attempt.backup is None:
            raise
        attempt.problem(error)
    return attempt.result()


class Attempt:
    """One migration. It keeps what is known, so that an error at any step cannot hide it."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.image = b""
        self.backup: Path | None = None  # from just before its file gets this name, unless that has certainly failed
        self.publication = Publication.UNCERTAIN
        self.verified = False
        self.sent = False  # the change may have reached the file
        self.problems: list[str] = []
        self.outcome = Outcome.UNKNOWN
        self.counts: tuple[int, ...] = ()

    def problem(self, error: BaseException) -> None:
        self.problems.append(message(error))

    def result(self) -> Migration:
        try:
            copy = look_at_copy(self.backup, self.image)
        except BaseException as error:  # Ctrl+C
            self.problem(error)
            copy = Copy.UNREADABLE
        # A proved new version without its copy is not a success: the user was promised both
        outcome = (Outcome.UNKNOWN if self.outcome is Outcome.SUCCESS and copy is not Copy.EQUAL else self.outcome)
        return Migration(outcome, self.backup, self.verified, copy, tuple(self.problems),
                         self.counts if outcome is Outcome.SUCCESS else (), self.publication)

    def run(self, file: BinaryIO, header: bytes) -> None:
        """The write lock is held from before the copy until the end, so no ATM window can change anything in between.

        Our own descriptor stays open as long: on Linux closing it would drop that lock.
        """
        db = connect(self.path)
        try:
            if not is_same(self.path, file, header):
                raise ValueError("во время проверки другая программа изменила базу. ATM её не изменил")
            db.execute("PRAGMA synchronous = EXTRA")
            db.execute("BEGIN IMMEDIATE")
            check_database(db)
            self.image = db.serialize()
            self.back_up(number(header, 60))
            self.change(db, file, header)
        except BaseException as error:
            if self.backup is None:
                raise
            self.problem(error)
        finally:
            try:
                db.close()
            except BaseException as error:
                if self.backup is None:
                    raise
                self.problem(error)

    def back_up(self, version: int) -> None:
        backup = self.path.with_name(f"{self.path.stem}-v{version}-backup-{datetime.now():%Y%m%d-%H%M%S}-"
                                     f"{secrets.token_hex(4)}.db")
        folder = os.stat(self.path.parent)
        self.backup = backup  # already now: an interruption at any later place must not lose the path
        try:
            publish(backup, self.image)
        except NameTaken:
            self.backup = None
            raise
        except BaseException:
            if not exists(backup):  # an error of looking leaves it uncertain
                self.backup = None
            elif look_at_copy(backup, self.image) is Copy.EQUAL:
                self.publication = Publication.CONFIRMED  # nobody else can have written this under a random name
            raise
        self.publication = Publication.CONFIRMED
        try:
            verify_backup(backup, folder)
            if look_at_copy(backup, self.image) is not Copy.EQUAL:
                raise ValueError("копия отличается от базы")
        except Exception as error:
            raise ValueError(f"резервная копия не прошла проверку, обновление не начато: {message(error)}") from error
        self.verified = True

    def change(self, db: sqlite3.Connection, file: BinaryIO, header: bytes) -> None:
        try:
            if not is_unchanged(self.path, file, header, self.image):
                raise ValueError("база изменилась во время копирования")
            upgrade(db, number(header, 60))
            check_database(db)
            check_unchanged_rows(self.image, db)
            self.sent = True
            db.execute("COMMIT")
        except BaseException as error:
            self.problem(error)
            if db.in_transaction:
                try:
                    db.execute("ROLLBACK")
                except BaseException as second:
                    self.sent = True
                    self.problems.append(f"отменить запись не удалось: {message(second)}")

    def decide(self, file: BinaryIO, header: bytes) -> None:
        try:
            if is_unchanged(self.path, file, header, self.image):
                self.outcome = Outcome.FAILED
            elif not self.sent:
                raise ValueError("ATM базу не изменил, но её или файлы рядом с ней изменила другая программа")
            else:
                self.counts = check_migrated(self.path, file, self.image, self.problem)
                self.outcome = Outcome.SUCCESS
        except BaseException as error:
            self.problem(error)


def is_unchanged(path: Path, file: BinaryIO, header: bytes, image: bytes) -> bool:
    file.seek(0)
    return file.readall() == image and is_same(path, file, header)


def check_migrated(path: Path, file: BinaryIO, image: bytes, report: Callable[[Exception], None]) -> tuple[int, ...]:
    """Prove that the original file is now a complete new version which still holds every old record.

    Another window may already have worked with it, so check_kept_rows allows what such a window can have done, and
    nothing else. Returns the numbers of the old records. An error of closing is only reported: it does not change
    what was read. It is too late to undo anything here, so a difference can only be told.
    """
    if not os.path.samestat(os.stat(path), os.fstat(file.fileno())):
        raise ValueError("файл базы заменён другим")
    store, old = Store(path), None
    try:
        old = open_image(image)
        with store._transaction("DEFERRED"):  # this also checks the whole new database, with every operation
            check_kept_rows(old, store._db)
        if not os.path.samestat(store._file, os.fstat(file.fileno())):
            raise ValueError("файл базы заменён другим")
        return tuple(count_records(old))
    finally:
        for each in (store, old):
            try:
                if each:
                    each.close()
            except Exception as error:
                report(error)


# Comparing the old records with those of the new version, each row with every column

Record = dict[str, str | int | None]


def open_image(image: bytes) -> sqlite3.Connection:
    """The database as it was before the change, in memory."""
    db = sqlite3.connect(":memory:", isolation_level=None)
    try:
        db.row_factory, db.text_factory = sqlite3.Row, decode
        db.deserialize(image)
        return db
    except BaseException:
        db.close()
        raise


def tables(db: sqlite3.Connection) -> list[str]:
    return [*COLUMNS, "baseline"] if db.execute("PRAGMA user_version").fetchone()[0] > 1 else ["projects", "tasks", "events"]


def pairs(table: str, old: sqlite3.Connection, new: sqlite3.Connection, more: bool) -> list[tuple[Record, Record]]:
    """Each old record with what has its number now. more: there may be later ones, with higher numbers."""
    before = [dict(row) for row in old.execute(f"SELECT * FROM {table} ORDER BY id")]
    after = [dict(row) for row in new.execute(f"SELECT * FROM {table} ORDER BY id")]
    last = before[-1]["id"] if before else 0
    after = [each for each in after if not more or each["id"] <= last]
    if [each["id"] for each in before] != [each["id"] for each in after]:
        raise ValueError(f"прежние записи в {table} отличаются от копии: одних не хватает или есть лишние")
    return list(zip(before, after))


def require(table: str, expected: Record, found: Record) -> None:
    for name, value in expected.items():
        if type(found[name]) is not type(value) or found[name] != value:
            raise ValueError(f"прежние записи в {table} отличаются от копии: запись #{expected['id']}, поле {name}")


def check_unchanged_rows(image: bytes, db: sqlite3.Connection) -> None:
    """Before COMMIT nobody else can have written, so there is nothing to allow."""
    old = open_image(image)
    try:
        for table in tables(old):
            for was, found in pairs(table, old, db, False):
                require(table, was, found)
        check_baseline(old, db)
    finally:
        old.close()


def check_baseline(old: sqlite3.Connection, new: sqlite3.Connection) -> None:
    expected = read_baseline(old) if "baseline" in tables(old) else highest(old)
    if read_baseline(new) != expected:
        raise ValueError("граница перехода не совпадает с копией")


def check_kept_rows(old: sqlite3.Connection, new: sqlite3.Connection) -> None:
    """Every old record is there, and differs at most by steps that a window has taken since the change.

    Projects, events and the baseline never change. A task and an operation may have gone on, see below. new has passed
    check_database in this transaction. So every later event belongs to exactly one applied operation of the right
    kind, and every link of an operation leads to the record that it has made.
    """
    limits = dict(zip(("project_id", "task_id", "event_id"), highest(old)))
    later: dict[int, list[Event]] = {}
    for row in new.execute("SELECT * FROM events WHERE id > ? ORDER BY id", (limits["event_id"],)):
        later.setdefault(row["task_id"], []).append(read_event(row))
    for table in tables(old):
        for was, found in pairs(table, old, new, True):
            if table == "tasks":
                was = advance_task(was, found, later.get(was["id"], []))
            elif table == "operations":
                was = advance_operation(was, found, limits)
            require(table, was, found)
    check_baseline(old, new)


def advance_task(was: Record, found: Record, events: list[Event]) -> Record:
    """The old task after these later events. Without events that is the old task itself, so a finished one is final.

    The status and the time come from the events. An event does not repeat the name of the simulator, the result or the
    error. Such a value is taken from the task as it is now, but only at the event that sets it, and only if there was
    none. So it can neither be replaced nor removed.
    """
    task = dict(was)
    for event in events:
        if event.from_status is None or event.from_status.value != task["status"] or (
                event.to_status not in TRANSITIONS[event.from_status]):
            raise ValueError(f"прежние записи в tasks отличаются от копии: запись #{was['id']}, событие #{event.id}")
        task.update(status=event.to_status.value, updated_at=event.at)
        name = FIELDS.get(event.to_status)
        if name and task[name] is None and found[name] is not None:
            task[name] = found[name]
    return task


def advance_operation(was: Record, found: Record, limits: dict[str, int]) -> Record:
    """The old operation after the only steps that exist: an open one ends once, and a final one is marked as seen.

    A link that was there stays. One that was missing may only lead to a record made later, by this very operation.
    """
    operation = dict(was)
    if was["state"] == State.INTENT.value and found["state"] in (State.APPLIED.value, State.ABANDONED.value):
        operation["state"] = found["state"]
        if found["state"] == State.APPLIED.value:
            for name, last in limits.items():
                if was[name] is None and isinstance(found[name], int) and found[name] > last:
                    operation[name] = found[name]
    if operation["state"] != State.INTENT.value and was["acknowledged"] == 0 and found["acknowledged"] == 1:
        operation["acknowledged"] = 1
    return operation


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
    """SQLite lets a TEXT column hold any bytes. connect() leaves those that are not UTF-8 as they are."""
    for name in names + optional:
        if not isinstance(row[name], str) and not (name in optional and row[name] is None):
            raise ValueError(f"в поле {name} не текст UTF-8")


def check_numbers(row: sqlite3.Row, *names: str, optional: tuple[str, ...] = ()) -> None:
    for name in names + optional:
        if not isinstance(row[name], int) and not (name in optional and row[name] is None):
            raise ValueError(f"в поле {name} не номер")


def check_times(row: sqlite3.Row, *names: str) -> None:
    """The one form in which every version of ATM writes times: 2026-01-31T23:59:59.000000+00:00."""
    for name in names:
        try:
            if not TIME.fullmatch(row[name]):
                raise ValueError
            datetime.fromisoformat(row[name])  # the 31st of February
        except ValueError:
            raise ValueError(f"в поле {name} не время UTC в формате ATM") from None


# The errors below name the record, the field and the reason. The value stays out: it may be anything

def read_status(row: sqlite3.Row, name: str) -> Status:
    try:
        return Status(row[name])
    except ValueError:
        raise ValueError(f"в поле {name} неизвестное состояние") from None


def read_project(row: sqlite3.Row) -> Project:
    try:
        check_text(row, "name", "created_at")
        check_times(row, "created_at")
    except ValueError as error:
        raise broken(f"проект #{row['id']}", str(error)) from error
    return Project(**row)


def read_task(row: sqlite3.Row) -> Task:
    try:
        check_text(row, "title", "description", "status", "created_at", "updated_at",
                   optional=("assignee", "result", "error"))
        check_numbers(row, "project_id")
        check_times(row, "created_at", "updated_at")
        return Task(**{**dict(row), "status": read_status(row, "status")})
    except ValueError as error:
        raise damaged(row["id"], None, str(error)) from error


def read_event(row: sqlite3.Row) -> Event:
    try:
        check_numbers(row, "task_id")
        check_text(row, "at", "to_status", "note", optional=("from_status",))
        check_times(row, "at")
        return Event(row["id"], row["task_id"], row["at"],
                     None if row["from_status"] is None else read_status(row, "from_status"),
                     read_status(row, "to_status"), row["note"])
    except ValueError as error:
        task = row["task_id"] if isinstance(row["task_id"], int) else "?"
        raise damaged(task, row["id"], str(error)) from error


OPERATION = """SELECT operations.*, events.to_status AS result, events.task_id AS event_task
    FROM operations LEFT JOIN events ON events.id = operations.event_id"""


def read_operation(row: sqlite3.Row) -> Operation:
    try:
        check_text(row, "token", "kind", "subject", "state", optional=("result",))
        check_numbers(row, "acknowledged", optional=("project_id", "task_id", "event_id"))
        for name, known in (("kind", Kind), ("state", State)):
            if row[name] not in {each.value for each in known}:
                raise ValueError(f"в поле {name} неизвестное значение")
        if not TOKEN.fullmatch(row["token"]):
            raise ValueError("в поле token не код операции")
        if len(row["subject"]) > SUBJECT:
            raise ValueError(f"в поле subject больше {SUBJECT} знаков")
        if clean(row["subject"]) != row["subject"]:
            raise ValueError("в поле subject недопустимые знаки")
        return Operation(row["token"], Kind(row["kind"]), row["subject"], State(row["state"]), row["project_id"],
                         row["task_id"], row["event_id"], row["result"] and read_status(row, "result"))
    except ValueError as error:
        raise broken(f"операция #{row['id']}", str(error)) from error


def read_baseline(db: sqlite3.Connection) -> list[int]:
    rows = db.execute("SELECT * FROM baseline").fetchall()
    if len(rows) != 1 or rows[0]["id"] != 1 or not all(isinstance(each, int) and each >= 0 for each in rows[0]):
        raise broken("граница перехода", "она отсутствует или записана неверно")
    return [rows[0][name] for name in ("projects", "tasks", "events")]


def check_operations(db: sqlite3.Connection, projects: dict[int, Project], tasks: dict[int, Task]) -> None:
    """Every operation must agree with the records that it names, and every later record must have its operation.

    Writers take turns, a rollback frees its number and nothing is ever deleted. So after the baseline each new record
    has exactly the next number, in the order of the operations. That leaves no room for a missing, repeated or
    exchanged reference.
    """
    previous, last = None, dict(zip(("projects", "tasks", "events"), read_baseline(db)))

    def follow(table: str, found: int | None) -> str | None:
        last[table] += 1
        return None if found == last[table] else f"она ссылается на запись #{found} в {table}, а должна на #{last[table]}"

    for number, row in enumerate(db.execute(f"{OPERATION} ORDER BY operations.id"), 1):
        each = read_operation(row)
        applied, problem = each.state is State.APPLIED, None
        if row["id"] != number:
            problem = f"ожидался номер {number}"
        elif previous and previous.state is State.INTENT:
            problem = "предыдущая операция ещё открыта"
        elif applied and each.kind is Kind.PROJECT:
            problem = follow("projects", each.project_id)
        elif applied:
            problem = follow("events", each.event_id) or (
                follow("tasks", each.task_id) if each.kind is Kind.TASK else None)
            if not problem and (each.result not in RESULTS[each.kind] or row["event_task"] != each.task_id):
                problem = f"событие #{each.event_id} не её"
        if each.project_id is not None and each.project_id not in projects:
            problem = problem or f"нет проекта #{each.project_id}"
        if each.kind is Kind.PROJECT and applied and not problem:
            if each.subject != clean(projects[each.project_id].name):
                problem = f"название проекта #{each.project_id} другое"
        if each.task_id is not None and not problem:
            task = tasks.get(each.task_id)
            if task is None or task.project_id != each.project_id:
                problem = f"задача #{each.task_id} не из проекта #{each.project_id}"
            elif each.subject != clean(task.title):
                problem = f"название задачи #{each.task_id} другое"
            elif each.state is State.INTENT and not RESULTS[each.kind] & TRANSITIONS[task.status]:
                problem = f"она открыта, но задача #{task.id} уже в состоянии {task.status.value}"
        started = previous and previous.kind is Kind.START and previous.state is State.APPLIED
        if not problem and (bool(started) != (each.kind is Kind.OUTCOME)
                            or started and previous.task_id != each.task_id):
            problem = "итог симуляции записан отдельно от её запуска"
        if problem:
            raise broken(f"операция #{row['id']}", problem)
        previous = each
    if previous and previous.kind is Kind.START and previous.state is State.APPLIED:
        raise broken("операции", "у последнего запуска симуляции нет операции итога")
    for (table, expected), found in zip(last.items(), highest(db)):
        if found != expected:
            raise broken("операции", f"последняя запись в {table} имеет номер {found}, а по операциям должна {expected}")


NO_BASELINE = (
    "база создана пробной сборкой ATM, которая не выпускалась, или повреждена. В ней нет сведений, без которых ATM не "
    "может проверить список операций, поэтому он её не открывает и не обновляет. ATM ничего не изменил, все данные "
    "остались в этом файле.\n\n"
    "Сохраните этот файл и все файлы рядом с ним. Не удаляйте, не переименовывайте и не заменяйте их. Рядом может лежать "
    "копия с «-v1-backup-» в имени. Это состояние ДО обновления: проектов, задач и событий, созданных позже, в ней НЕТ. "
    "Если база сразу была создана этой сборкой, такой копии нет.\n\nЧтобы начать заново, укажите ATM другой путь")


def check_database(db: sqlite3.Connection) -> None:
    """The whole database, inside the caller's transaction. Records come first, because their errors name a place."""
    if db.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID:
        raise ValueError("это не база ATM")
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version not in SCHEMAS:
        raise ValueError(f"неподдерживаемая версия базы ATM: {version}")
    found = {row[0] for row in db.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL")}
    if version == 2 and BASELINE not in found:
        raise NoBaseline(NO_BASELINE)
    if found != set(SCHEMAS[version]):
        raise DamagedDatabase("структура базы ATM изменена или неполна")
    projects = [read_project(row) for row in db.execute("SELECT * FROM projects ORDER BY id")]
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
    if version > 1:
        check_operations(db, {project.id: project for project in projects}, {task.id: task for task in tasks})
    problem = db.execute("PRAGMA integrity_check(1)").fetchone()[0]
    if problem != "ok":
        raise DamagedDatabase(f"база ATM повреждена: {clean(str(problem), 200)}")
    if db.execute("PRAGMA foreign_key_check").fetchone():
        raise DamagedDatabase("база ATM повреждена: запись ссылается на отсутствующую")


def connect(path: Path) -> sqlite3.Connection:
    """Open an existing file. SQLite looks at the files next to it only when the first statement runs."""
    db = sqlite3.connect(f"{path.as_uri()}?mode=rw", uri=True, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.text_factory = decode
    return db


def decode(data: bytes) -> str | bytes:
    """Text that is not UTF-8 stays bytes, so check_text can name its record. SQLite's own error would repeat it."""
    try:
        return data.decode()
    except UnicodeDecodeError:
        return data


def check_version_2(path: Path, file: BinaryIO, header: bytes) -> None:
    """Before the user is asked anything. A database without a baseline must not be offered a migration.

    This only reads: SQLite opens the file, but nothing is written to it.
    """
    db = connect(path)
    try:
        if not is_same(path, file, header):
            raise ValueError("во время проверки другая программа изменила базу или файл рядом с ней. ATM базу не открыл")
        db.execute("BEGIN")
        check_database(db)
        db.execute("COMMIT")
    finally:
        db.close()


def clean(text: str, limit: int = SUBJECT) -> str:
    """One safe and short line. An operation must carry this form of the name that it is about."""
    text = UNSAFE.sub(" ", text).strip(" ")
    return text if len(text) <= limit else f"{text[:limit - 1]}\N{HORIZONTAL ELLIPSIS}"


STUCK = "прежняя запись не завершена. Закройте ATM и запустите его снова"


class Store:
    def __init__(self, path: Path) -> None:
        """Open an existing ATM database, or raise without letting SQLite process it."""
        self._path = path = path.resolve()
        check_place(path.parent)
        self._folder = os.stat(path.parent)
        with recognized(path) as (file, header, names):
            if names or is_wal(header):
                raise needs_recovery(path, header, names)
            if number(header, 60) != SCHEMA_VERSION:
                if number(header, 60) == 2:
                    check_version_2(path, file, header)
                raise NeedsMigration
            self._db = connect(path)
            try:
                if not is_same(path, file, header):
                    raise ValueError("во время проверки другая программа изменила базу или файл рядом с ней. "
                                     "ATM базу не открыл")
                self._file = os.fstat(file.fileno())
            except BaseException:
                self._db.close()
                raise
        # Operations of this window: what it knows about them even if the database cannot be read
        self.recent: dict[str, Operation] = {}
        self._outcome: str | None = None  # token of the outcome that a simulation in this window still owes
        self._own: set[int] = set()  # events written by this window
        self._announced: tuple[str, Row] | None = None  # for atm_writer: token, and what it is asked about
        self._expected: Change | None = None  # for atm_row: the only row that may be written now
        self._written: list[Change] = []  # by the transaction that is running
        self._pending: list[str] = []  # operations that depend on its COMMIT
        self._unrecorded: set[str] = set()  # settled, and certainly without a record in the database
        self._presented = False
        self._inside = False  # a transaction of _transaction() is running, so uncommitted rows may be read
        # Our own descriptor is closed by now: on Linux closing it later would drop the locks of SQLite
        try:
            self._db.execute("PRAGMA foreign_keys = ON")
            # Without EXTRA the last change may be undone if the power fails right after COMMIT
            self._db.execute("PRAGMA synchronous = EXTRA")
            # Without this SQLite would not run our functions in a trigger, and every write would fail
            self._db.execute("PRAGMA trusted_schema = ON")
            # With this a REPLACE runs the triggers that refuse a deletion. Otherwise it would remove a row silently
            self._db.execute("PRAGMA recursive_triggers = ON")
            self._db.create_function("atm_writer", -1, self._authorize)
            self._db.create_function("atm_row", -1, self._compare)
            with self._transaction("DEFERRED"):
                self._seen = self._last_event()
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
            if number(header, 60) != SCHEMA_VERSION:
                raise ValueError("версия базы изменилась. ATM ничего не изменил. Запустите ATM снова")

    def close(self) -> None:
        self._db.close()

    def _authorize(self, *row: str | int | None) -> str:
        """atm_writer: may this row be written, and for which operation? An announcement is good for one row."""
        token, expected = self._announced or ("", None)
        self._announced = None
        return token if row == expected else ""

    def _compare(self, table: str, *values: str | int | None) -> int:
        """atm_row: is the row, as it is now in the table, exactly the announced one? Each column counts."""
        change, self._expected = self._expected, None
        if change is None or table != change.table:
            return 0
        expected = (change.before or ()) + change.after
        if [(type(each), each) for each in values] != [(type(each), each) for each in expected]:
            return 0
        self._written.append(change)
        return 1

    def _write(self, token: str, change: Change) -> None:
        """The only way to change a row. The statement and both announcements are made from the same change."""
        names, new = COLUMNS[change.table], dict(zip(COLUMNS[change.table], change.after))
        if change.before is None:
            sql = f"INSERT INTO {change.table}({', '.join(names)}) VALUES({', '.join('?' * len(names))})"
            values = change.after
        else:
            sql = f"UPDATE {change.table} SET {', '.join(f'{name} = ?' for name in names[1:])} WHERE id = ?"
            values = (*change.after[1:], change.before[0])
        about: dict[tuple[str, bool], Callable[[], Row]] = {
            ("projects", True): lambda: ("project", new["name"]),
            ("tasks", True): lambda: ("task", new["project_id"], new["title"], new["description"]),
            ("tasks", False): lambda: ("status", new["id"], change.before[names.index("status")], new["status"]),
            ("events", True): lambda: ("event", new["task_id"], new["from_status"], new["to_status"]),
            ("operations", True): lambda: ("intent", new["kind"], new["subject"], new["project_id"], new["task_id"]),
            ("operations", False): lambda: ("end", new["state"], new["acknowledged"], new["project_id"],
                                            new["task_id"], new["event_id"])}
        announcement = token, about[change.table, change.before is None]()
        if token in self._pending and self.recent[token].phase is Phase.RECORDED:
            self._mark(token, State.INTENT, Phase.STARTED)
        done = len(self._written)
        self._announced, self._expected = announcement, change
        try:
            self._db.execute(sql, values)
        finally:
            self._announced = self._expected = None
        if self._written[done:] != [change]:
            raise RuntimeError(f"запись в {change.table} не выполнена")

    def _row(self, table: str, column: str, value: str | int) -> tuple[str | int | None, ...]:
        """A whole row as it is under the write lock."""
        names = ", ".join(COLUMNS[table])
        row = self._db.execute(f"SELECT {names} FROM {table} WHERE {column} = ?", (value,)).fetchone()
        if row is None:
            raise LookupError(f"нет записи в {table}")
        return tuple(row)

    def _next(self, table: str) -> int:
        """The number of a new row. Nothing is ever deleted, and the write lock keeps others out."""
        return self._db.execute(f"SELECT coalesce(max(id), 0) + 1 FROM {table}").fetchone()[0]

    def _mark(self, token: str, state: State | None, phase: Phase | None) -> None:
        self.recent[token] = replace(self.recent[token], state=state, phase=phase)

    @contextlib.contextmanager
    def _transaction(self, mode: str = "IMMEDIATE", pending: list[str] | None = None) -> Iterator[None]:
        """IMMEDIATE for writing. DEFERRED for reading: every read inside sees the same state of the database.

        Either way the whole database is checked first, in the same transaction, so nothing can change in between.
        pending are the operations whose fate depends on this COMMIT; more may be added inside. They are unknown from
        just before COMMIT, not only after an error: whatever happens then, even Ctrl+C, cannot pass for an answer.
        """
        if self._db.in_transaction:
            # A failed ROLLBACK. On Linux even looking at the file now would drop the lock of that transaction
            raise OpenOperation(STUCK)
        self._check_files()
        self._pending, sent = [] if pending is None else pending, False
        self._db.execute(f"BEGIN {mode}")
        self._inside = True
        try:
            check_database(self._db)
            self._written, before = [], self._db.total_changes
            yield
            if self._db.total_changes - before != len(self._written):
                raise RuntimeError("записано не то число строк, которое было объявлено")
            for token in self._pending:
                self._mark(token, None, self.recent[token].phase if self.recent[token].phase is Phase.REQUESTED
                           else Phase.COMMITTING)
            sent = True
            self._db.execute("COMMIT")
        except BaseException:
            if self._db.in_transaction:
                self._db.execute("ROLLBACK")
                sent = self._db.in_transaction  # it has worked, so whatever was sent is undone
            if not sent and not self._db.in_transaction:
                self._undone()
            raise
        finally:
            self._pending, self._inside = [], False

    @property
    def stuck(self) -> bool:
        """A ROLLBACK has failed, so this connection still shows what is not saved. Only a restart helps."""
        return self._db.in_transaction and not self._inside

    def _check_usable(self) -> None:
        if self.stuck:
            raise OpenOperation(STUCK)

    def _undone(self) -> None:
        """The transaction is over and nothing of it is in the database."""
        first, *added = self._pending or [None]
        for token in added:  # an outcome that would have been recorded with the start of its simulation
            self.recent.pop(token, None)
        # An intent that was only requested stays unknown until the fence has looked
        if first in self.recent and self.recent[first].phase in (Phase.STARTED, Phase.COMMITTING):
            self._mark(first, State.INTENT, Phase.UNDONE)

    # Operations

    def _intend(self, kind: Kind, subject: str, check: Callable[[], Task | None], project_id: int | None = None,
                task_id: int | None = None) -> Operation:
        """The first transaction. It changes nothing but the list of operations.

        If its COMMIT fails, nobody knows whether the intent is there, and the change is not even tried.
        check refuses a request that cannot succeed, and returns the task if the request is about an existing one.
        """
        operation = Operation(secrets.token_hex(16), kind, clean(subject), None, project_id, task_id,
                              phase=Phase.REQUESTED)
        pending: list[str] = []
        try:
            with self._transaction(pending=pending):
                task = check()
                if task:
                    operation = replace(operation, subject=clean(task.title), project_id=task.project_id)
                found = self._db.execute(f"{OPERATION} WHERE state = 'intent'").fetchone()
                if found or not all(each.settled for each in self.recent.values()):
                    raise OpenOperation("есть незавершённая операция"
                                        + (f" {found['token'][:8]} («{found['subject']}»)" if found else "")
                                        + ". Пока она не разобрана, ничего нельзя менять")
                self._request(operation)
            self._mark(operation.token, State.INTENT, Phase.RECORDED)  # COMMIT has returned, so the intent is there
        except BaseException as error:
            self._settle_after(error, operation.token)
            raise
        return self.recent[operation.token]

    def _request(self, operation: Operation) -> None:
        """Write an intent. Until COMMIT has returned nobody knows whether it is recorded."""
        self.recent[operation.token] = operation
        self._pending.append(operation.token)
        self._write(operation.token, Change("operations", None, (
            self._next("operations"), operation.token, operation.kind.value, operation.subject, State.INTENT.value,
            operation.project_id, operation.task_id, None, 0)))

    def _end(self, operation: Operation, state: State) -> None:
        """Give an open operation its final state and its links."""
        before = self._row("operations", "token", operation.token)
        number, token, kind, subject, old, *_, seen = before
        if old != State.INTENT.value:
            raise OpenOperation(f"операция {token[:8]} уже закрыта")
        self._write(token, Change("operations", before, (number, token, kind, subject, state.value, operation.project_id,
                                                         operation.task_id, operation.event_id, seen)))

    def _apply(self, operation: Operation, change: Callable[[], tuple[T, Operation]]) -> T:
        """The second transaction: the change itself, only if the intent is still open.

        The returned record is read before COMMIT, and nothing is read after it.
        """
        token, outcome, pending = operation.token, None, [operation.token]
        self._outcome = None  # one attempt: after an error only the fence may touch the operation
        try:
            with self._transaction(pending=pending):
                if not self._db.execute("SELECT 1 FROM operations WHERE token = ? AND state = 'intent'",
                                        (token,)).fetchone():
                    raise OpenOperation("операцию закрыло другое окно ATM")
                record, done = change()
                self._end(done, State.APPLIED)
                if operation.kind is Kind.START:
                    outcome = Operation(secrets.token_hex(16), Kind.OUTCOME, operation.subject, None,
                                        done.project_id, done.task_id, phase=Phase.REQUESTED)
                    self._request(outcome)
                if tuple((each.table, each.before is None) for each in self._written) != WRITES[operation.kind]:
                    raise RuntimeError("записаны не те строки, из которых состоит эта операция")
            self.recent[token] = replace(done, state=State.APPLIED, phase=None)
            if outcome:
                self._mark(outcome.token, State.INTENT, Phase.RECORDED)
                self._outcome = outcome.token
            if done.event_id:
                self._own.add(done.event_id)
        except BaseException as error:
            self._settle_after(error, *pending)
            raise
        return record

    def _settle_after(self, error: BaseException, *tokens: str) -> None:
        """One attempt right after an error. If it fails too, the operation stays open until settle() succeeds."""
        try:
            self.settle(tokens)
        except Exception as problem:
            error.add_note(f"Операция не разобрана: {message(problem)}")

    def settle(self, tokens: tuple[str, ...] | None = None) -> None:
        """The fence, for the operations of this window: find out how they ended, and close those that did not.

        Whoever gets the write lock first decides. Repeating it changes nothing.
        """
        waiting = [each for each in self.recent.values()
                   if not each.settled and (tokens is None or each.token in tokens)]
        if not waiting:
            return
        found, missing = {}, set()
        with self._transaction():
            for each in waiting:
                now_there = self._find(each.token)
                if now_there and now_there.state is State.INTENT:
                    self._end(now_there, State.ABANDONED)
                    now_there = replace(now_there, state=State.ABANDONED)
                # Without a record the first transaction was never committed, so the second one never began
                found[each.token] = now_there or replace(each, state=State.ABANDONED, phase=None)
                if now_there is None:
                    missing.add(each.token)
        self.recent.update(found)
        self._unrecorded |= missing
        for token in missing:
            if found[token].kind is Kind.OUTCOME:  # its start was not saved, so there is no outcome to tell about
                del self.recent[token]
        self._own.update(each.event_id for each in found.values() if each.event_id)
        if self._outcome in found:  # the simulation itself was interrupted before its outcome was tried
            self._outcome = None

    def _find(self, token: str) -> Operation | None:
        row = self._db.execute(f"{OPERATION} WHERE token = ?", (token,)).fetchone()
        return row and read_operation(row)

    def adopt(self, operation: Operation) -> None:
        """Take over an operation that another window or an earlier run has left open. settle() then closes it."""
        self.recent.setdefault(operation.token, replace(operation, state=None, phase=None))

    def forget_settled(self) -> None:
        self.recent = {token: each for token, each in self.recent.items() if not each.settled}

    def presenter(self, surface: Surface) -> Presenter:
        """The only way to mark results as seen. It is given out once, to the window that shows them."""
        if self._presented:
            raise RuntimeError("показ итогов уже поручен окну ATM")
        self._presented = True
        return Presenter(self, surface)

    def _mark_seen(self, shown: tuple[Operation, ...]) -> None:
        """For the Presenter alone: it has shown these results. Until this is saved, they are shown again.

        What was shown is not believed: each operation must be final in the database, and the same in everything. One
        that is not refuses them all, and then nothing changes, neither there nor in what this window knows. Doing it
        twice is harmless.
        """
        def refuse(each: Operation) -> None:
            raise OpenOperation(f"операцию {each.token[:8]} нельзя отметить просмотренной: она не разобрана или "
                                "показана не так, как записана")

        for each in shown:
            mine = self.recent.get(each.token)
            if not each.settled or each.token == self._outcome or mine and mine != each:
                refuse(each)
        with self._transaction():
            for each in shown:
                stored = self._find(each.token)
                if stored is None:
                    if each.token in self._unrecorded and each.state is State.ABANDONED:
                        continue  # settle() has made sure of it, so there is nothing to mark
                    raise LookupError(f"нет операции {each.token[:8]}")
                if stored != each:
                    refuse(each)
                before = self._row("operations", "token", each.token)
                if not before[-1]:
                    self._write(each.token, Change("operations", before, (*before[:-1], 1)))
        for each in shown:
            self.recent.pop(each.token, None)

    def notice(self, text: str) -> Path:
        """Save a message next to the database when the window cannot show it."""
        return write_notice(self._path.parent, self._folder, text)

    # Changes

    def create_project(self, name: str) -> Project:
        name = " ".join(name.split())
        if not name:
            raise ValueError("введите название проекта")

        def check() -> None:
            if self._db.execute("SELECT 1 FROM projects WHERE name = ?", (name,)).fetchone():
                raise ValueError(f"проект «{name}» уже есть")

        operation = self._intend(Kind.PROJECT, name, check)

        def change() -> tuple[Project, Operation]:
            check()
            new = self._next("projects"), name, now()
            self._write(operation.token, Change("projects", None, new))
            return Project(*new), replace(operation, project_id=new[0])

        return self._apply(operation, change)

    def create_task(self, project_id: int, title: str, description: str) -> Task:
        title, description = " ".join(title.split()), description.strip()
        if not title:
            raise ValueError("введите название задачи")

        def check() -> None:
            """Two equal tasks are allowed, but not because this window has not seen the other one yet."""
            for task_id, event_id in self._db.execute(
                    "SELECT tasks.id, events.id FROM tasks JOIN events ON events.task_id = tasks.id"
                    " WHERE from_status IS NULL AND events.id > ? AND project_id = ? AND title = ? AND description = ?",
                    (self._seen, project_id, title, description)):
                if event_id not in self._own:
                    raise ValueError(f"такая же задача #{task_id} появилась в другом окне после обновления экрана. "
                                     "Проверьте её. Если нужна ещё одна, повторите")

        operation = self._intend(Kind.TASK, title, check, project_id)

        def change() -> tuple[Task, Operation]:
            check()
            new, moment = self._next("tasks"), now()
            self._write(operation.token, Change("tasks", None, (
                new, project_id, title, description, None, Status.CREATED.value, None, None, moment, moment)))
            event = self._add_event(operation.token, new, moment, None, Status.CREATED, "Задача создана")
            return self.task(new), replace(operation, task_id=new, event_id=event, result=Status.CREATED)

        return self._apply(operation, change)

    def change(self, task_id: int, to: Status, note: str, *, assignee: str | None = None, result: str | None = None,
               error: str | None = None) -> Task:
        """Move a task to another status and record the event. The current status is read inside the transaction.

        The outcome of a simulation uses the operation that was recorded together with its start. Each status has its
        own field: an assignment names the simulator, a completed task has a result and a failed one an error.
        """
        needed = FIELDS.get(to)
        given = {"assignee": assignee, "result": result, "error": error}
        if [name for name, value in given.items() if value is not None] != ([needed] if needed else []):
            raise ValueError(f"для состояния {to.value} переданы не те поля")

        def check() -> Task:
            task = self.task(task_id)
            if to not in TRANSITIONS[task.status]:
                raise InvalidTransition(f"переход {task.status.value} -> {to.value} невозможен")
            return task

        operation = self._outcome and self.recent[self._outcome]
        if not (operation and operation.task_id == task_id and to in RESULTS[Kind.OUTCOME]):
            operation = self._intend_change(task_id, to, check)

        def change() -> tuple[Task, Operation]:
            current, moment = check().status, now()
            before = self._row("tasks", "id", task_id)
            number, project, title, description, old_assignee, _, _, _, created, _ = before
            self._write(operation.token, Change("tasks", before, (
                number, project, title, description, assignee or old_assignee, to.value, result, error, created, moment)))
            event = self._add_event(operation.token, task_id, moment, current, to, note)
            return self.task(task_id), replace(operation, event_id=event, result=to)

        return self._apply(operation, change)

    def _intend_change(self, task_id: int, to: Status, check: Callable[[], Task]) -> Operation:
        kind = {Status.ASSIGNED: Kind.ASSIGN, Status.RUNNING: Kind.START, Status.INTERRUPTED: Kind.INTERRUPT}.get(to)

        def allowed() -> Task:
            task = check()
            if kind is None:
                raise OpenOperation("эта симуляция больше не ждёт итога")
            return task

        return self._intend(kind or Kind.OUTCOME, "", allowed, None, task_id)

    def _add_event(self, token: str, task_id: int, at: str, before: Status | None, after: Status, note: str) -> int:
        number = self._next("events")
        self._write(token, Change("events", None, (number, task_id, at, before.value if before else None, after.value,
                                                   note)))
        return number

    def _last_event(self) -> int:
        return self._db.execute("SELECT coalesce(max(id), 0) FROM events").fetchone()[0]

    # These read single records and check only those. The whole database is checked by snapshot() and before a write

    def _read(self, sql: str, *values: int) -> list[sqlite3.Row]:
        self._check_usable()
        return self._db.execute(sql, values).fetchall()

    def task(self, task_id: int) -> Task:
        rows = self._read("SELECT * FROM tasks WHERE id = ?", task_id)
        if not rows:
            raise LookupError(f"нет задачи {task_id}")
        return read_task(rows[0])

    def projects(self) -> list[Project]:
        return [read_project(row) for row in self._read("SELECT * FROM projects ORDER BY id")]

    def tasks(self, project_id: int) -> list[Task]:
        return [read_task(row) for row in self._read("SELECT * FROM tasks WHERE project_id = ? ORDER BY id", project_id)]

    def events(self, task_id: int) -> list[Event]:
        return [read_event(row) for row in self._read("SELECT * FROM events WHERE task_id = ? ORDER BY id", task_id)]

    def snapshot(self, project_id: int | None = None, task_id: int | None = None) -> Snapshot:
        """Everything the window shows, read in one transaction so that its parts always agree."""
        with self._transaction("DEFERRED"):
            projects = self.projects()
            project = next((each for each in projects if each.id == project_id), None)
            tasks = self.tasks(project.id) if project else []
            task = next((each for each in tasks if each.id == task_id), None)
            events = self.events(task.id) if task else []
            operations = [read_operation(row) for row in
                          self._db.execute(f"{OPERATION} WHERE acknowledged = 0 ORDER BY operations.id")]
            seen = self._last_event()
        self._seen = seen
        return Snapshot(projects, project, tasks, task, events, operations)
