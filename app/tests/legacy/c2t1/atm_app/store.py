"""SQLite storage. A task change and its history event are always written in one transaction.

Every change takes two transactions. The first records an intent under a random token. The second makes the change and
marks the intent as applied. If anything goes wrong, a third one, the fence, marks the intent as abandoned unless it has
been applied. All three take the write lock, so after the fence the change cannot be committed any more, however late
it comes. That is what makes "saved" and "not saved" exact, also after a restart.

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
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import BinaryIO, TypeVar

from .model import (RESULTS, SIMULATED, TRANSITIONS, Event, InvalidTransition, Kind, Operation, Project, Snapshot,
                    State, Status, Task)

T = TypeVar("T")

APPLICATION_ID = 0x41544D50  # "ATMP": differs from the prototype, so neither can open the other's file
SCHEMA_VERSION = 2
NOTICE = "atm-notice-"  # these names belong to ATM's notices, so a new database cannot take one
NOTICE_ATTEMPTS = 3
SIDECARS = ("-journal", "-wal", "-shm")  # files that SQLite keeps next to a database
SIDECAR_WAIT = 5.0  # seconds; another ATM window has a journal for a moment during each write
HEADER = 100  # bytes
JOURNAL_MAGIC = bytes.fromhex("d9d505f920a163d7")
WAL_MAGIC = (0x377F0682, 0x377F0683)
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


OPERATIONS = (
    f"""CREATE TABLE operations(
        id INTEGER PRIMARY KEY, token TEXT NOT NULL UNIQUE, kind TEXT NOT NULL, subject TEXT NOT NULL,
        state TEXT NOT NULL, project_id INTEGER REFERENCES projects(id), task_id INTEGER REFERENCES tasks(id),
        event_id INTEGER UNIQUE REFERENCES events(id), acknowledged INTEGER NOT NULL DEFAULT 0,
        CHECK (length(token) = 32 AND token NOT GLOB '*[^0-9a-f]*'),
        CHECK (kind IN ({values(Kind)})),
        CHECK (state IN ({values(State)})),
        CHECK (length(subject) <= 100),
        CHECK ((project_id IS NULL) = (kind = 'project' AND state <> 'applied')),
        CHECK ((task_id IS NULL) = (kind = 'project' OR (kind = 'task' AND state <> 'applied'))),
        CHECK ((event_id IS NULL) = (kind = 'project' OR state <> 'applied')),
        CHECK (acknowledged IN (0, 1) AND NOT (acknowledged = 1 AND state = 'intent')))""",
    "CREATE UNIQUE INDEX operations_one_intent ON operations(state) WHERE state = 'intent'",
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
    # An older ATM window knows nothing about operations. These stop it if it is still open after the migration
    *(f"""CREATE TRIGGER {table}_{action.lower()}_in_operation BEFORE {action} ON {table}
        WHEN NOT EXISTS (SELECT 1 FROM operations WHERE state = 'intent')
        BEGIN SELECT RAISE(ABORT, 'a change needs an open operation'); END"""
      for table, action in (("projects", "INSERT"), ("tasks", "INSERT"), ("tasks", "UPDATE"), ("events", "INSERT"))),
)
SCHEMA = SCHEMA_V1 + OPERATIONS
SCHEMAS = {1: SCHEMA_V1, 2: SCHEMA}


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


class DamagedDatabase(ValueError):
    """The database is ATM's own, but ATM cannot have written what it contains. Nothing is repaired."""


class NeedsRecovery(Exception):
    """An ATM database that must not be opened in place: SQLite would replay or delete the files next to it."""

    def __init__(self, names: list[str]) -> None:
        super().__init__(", ".join(names) or "режим WAL")
        self.names = names


class NeedsMigration(Exception):
    """A database of an earlier ATM. It is not even opened until the user agrees."""


class OpenOperation(ValueError):
    """An earlier operation has not been settled, so nothing else may be changed."""


@dataclass(frozen=True)
class Recovered:
    path: Path
    projects: int
    tasks: int
    events: int


@dataclass(frozen=True)
class Migrated:
    backup: Path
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
        return open(os.open(name, flags, 0o600, dir_fd=parent), "wb")
    finally:
        os.close(parent)


def windows_create_new(folder: Path, name: str, expected: os.stat_result) -> BinaryIO:
    import msvcrt
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.restype = ctypes.c_void_p
    handle = kernel.CreateFileW(
        ctypes.c_wchar_p(str(folder / name)),
        ctypes.c_uint32(0x40000000 | 0x80),  # GENERIC_WRITE, FILE_READ_ATTRIBUTES
        ctypes.c_uint32(1), None,  # FILE_SHARE_READ
        ctypes.c_uint32(1),  # CREATE_NEW
        ctypes.c_uint32(0x80 | 0x200000), None)  # FILE_ATTRIBUTE_NORMAL, FILE_FLAG_OPEN_REPARSE_POINT
    if handle is None or handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    file = open(msvcrt.open_osfhandle(handle, os.O_WRONLY), "wb")
    try:
        # A folder on the way may have become a link. Then the file is new but not here: it stays empty
        real = ctypes.create_unicode_buffer(32768)
        if not kernel.GetFinalPathNameByHandleW(ctypes.c_void_p(handle), real, len(real), 0):
            raise ctypes.WinError(ctypes.get_last_error())
        if Path(real.value).name != name or not os.path.samestat(os.stat(Path(real.value).parent), expected):
            raise OSError(f"папка {folder} заменена другой")
    except BaseException:
        file.close()
        raise
    return file


def sync_folder(folder: Path) -> None:
    """Ask Linux to write the new name down. Windows documents no way to do this, so nothing is claimed there."""
    if sys.platform == "linux":
        descriptor = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
        try:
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
        sync_folder(folder)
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
    if path.name.lower().startswith(NOTICE):
        raise ValueError(f"имена {NOTICE}* заняты под уведомления ATM. Выберите другое имя базы")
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
    result = path.with_name(f"{path.stem}-restored-{datetime.now():%Y%m%d-%H%M%S}.db")
    publish(result, image)
    return Recovered(result, *counts)


def count_records(db: sqlite3.Connection) -> list[int]:
    return [db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] for table in ("projects", "tasks", "events")]


def back_up(path: Path, image: bytes) -> Path:
    """Save the image under a new name and prove that it can be read back as a complete ATM database."""
    backup = path.with_name(f"{path.stem}-v1-backup-{datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(4)}.db")
    publish(backup, image)
    try:
        sync_folder(backup.parent)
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
            file.seek(0)
            if file.readall() != image:
                raise ValueError("копия отличается от базы")
    except Exception as error:
        raise ValueError(f"резервная копия {backup} не прошла проверку, база не изменена: {error}") from error
    return backup


def migrate_database(path: Path) -> Migrated:
    """Add the table of operations to a version 1 database, after saving a verified copy. Old rows are not touched.

    The write lock is held from before the copy until the end, so no ATM window can change anything in between. Our own
    descriptor stays open as long: on Linux closing it would drop that lock.
    """
    path = path.resolve()
    check_place(path.parent)
    with recognized(path) as (file, header, names):
        if names or is_wal(header):
            raise NeedsRecovery(names)
        if number(header, 60) != 1:
            raise ValueError(f"база уже не версии 1: {path}")
        db = connect(path)
        try:
            if not is_same(path, file, header):
                raise ValueError("во время проверки другая программа изменила базу. ATM её не изменил")
            db.execute("PRAGMA synchronous = EXTRA")
            db.execute("BEGIN IMMEDIATE")
            check_database(db)
            counts = count_records(db)
            image = db.serialize()
            backup = back_up(path, image)
            file.seek(0)
            if file.readall() != image or not is_same(path, file, header):
                raise ValueError(f"база изменилась во время копирования. ATM её не изменил. Копия: {backup}")
            for statement in OPERATIONS:
                db.execute(statement)
            db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            check_database(db)
            if count_records(db) != counts:
                raise ValueError(f"число записей изменилось. База не изменена. Копия: {backup}")
            finish_migration(db, path, file, image, backup)
        finally:
            db.close()
    return Migrated(backup, *counts)


def finish_migration(db: sqlite3.Connection, path: Path, file: BinaryIO, image: bytes, backup: Path) -> None:
    """COMMIT. If it reports an error, the file itself says whether the new version is there."""
    try:
        db.execute("COMMIT")
    except sqlite3.Error as error:
        if db.in_transaction:
            db.execute("ROLLBACK")
        db.close()
        try:
            file.seek(0)
            now_there = file.readall()
            if sidecars(path):
                raise ValueError("рядом с базой остались файлы сбоя")
            if now_there == image:
                raise ValueError(f"база осталась прежней, версии 1: {error}") from error
            Store(path).close()
        except Exception as problem:
            raise ValueError(f"переход не завершён: {problem}. Проверенная копия базы: {backup}") from error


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


OPERATION = """SELECT operations.*, events.to_status AS result, events.task_id AS event_task
    FROM operations LEFT JOIN events ON events.id = operations.event_id"""


def read_operation(row: sqlite3.Row) -> Operation:
    try:
        check_text(row, "token", "kind", "subject", "state", optional=("result",))
        if row["kind"] not in {each.value for each in Kind} or row["state"] not in {each.value for each in State}:
            raise ValueError("неизвестный вид или состояние операции")
        return Operation(row["token"], Kind(row["kind"]), row["subject"], State(row["state"]), row["project_id"],
                         row["task_id"], row["event_id"], row["result"] and read_status(row["result"]))
    except ValueError as error:
        raise broken(f"операция #{row['id']}", str(error)) from error


def check_operations(db: sqlite3.Connection, tasks: dict[int, Task]) -> None:
    """Every operation must agree with the records that it names, and every later record must have its operation."""
    previous, last_event, covered = None, 0, {"projects": set(), "events": set()}
    for number, row in enumerate(db.execute(f"{OPERATION} ORDER BY operations.id"), 1):
        each = read_operation(row)
        problem = None
        if row["id"] != number:
            problem = f"ожидался номер {number}"
        elif previous and previous.state is State.INTENT:
            problem = "предыдущая операция ещё открыта"
        elif each.state is State.APPLIED and each.kind is Kind.PROJECT:
            covered["projects"].add(each.project_id)
        elif each.state is State.APPLIED:
            if each.result not in RESULTS[each.kind] or row["event_task"] != each.task_id:
                problem = f"событие #{each.event_id} не её"
            elif each.event_id <= last_event:
                problem = f"событие #{each.event_id} записано не по порядку"
            last_event = each.event_id
            covered["events"].add(each.event_id)
        if each.task_id is not None and not problem:
            task = tasks.get(each.task_id)
            if task is None or task.project_id != each.project_id:
                problem = f"задача #{each.task_id} не из проекта #{each.project_id}"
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
    for table, known in covered.items():
        if known:
            extra = [row[0] for row in db.execute(f"SELECT id FROM {table} WHERE id > ? ORDER BY id", (min(known),))
                     if row[0] not in known]
            if extra:
                raise broken("операции", f"запись #{extra[0]} в {table} сделана без операции")


def check_database(db: sqlite3.Connection) -> None:
    """The whole database, inside the caller's transaction. Records come first, because their errors name a place."""
    if db.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID:
        raise ValueError("это не база ATM")
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version not in SCHEMAS:
        raise ValueError(f"неподдерживаемая версия базы ATM: {version}")
    found = {row[0] for row in db.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL")}
    if found != set(SCHEMAS[version]):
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
    if version > 1:
        check_operations(db, {task.id: task for task in tasks})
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


def clean(text: str) -> str:
    """A short description of an operation for messages. It is never compared with anything."""
    text = " ".join("".join(each if each.isprintable() else " " for each in text).split())
    return text if len(text) <= 80 else f"{text[:79]}\N{HORIZONTAL ELLIPSIS}"


class Store:
    def __init__(self, path: Path) -> None:
        """Open an existing ATM database, or raise without letting SQLite process it."""
        self._path = path = path.resolve()
        check_place(path.parent)
        self._folder = os.stat(path.parent)
        with recognized(path) as (file, header, names):
            if names or is_wal(header):
                raise NeedsRecovery(names)
            if number(header, 60) != SCHEMA_VERSION:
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
        # Our own descriptor is closed by now: on Linux closing it later would drop the locks of SQLite
        try:
            self._db.execute("PRAGMA foreign_keys = ON")
            # Without EXTRA the last change may be undone if the power fails right after COMMIT
            self._db.execute("PRAGMA synchronous = EXTRA")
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

    @contextlib.contextmanager
    def _transaction(self, mode: str = "IMMEDIATE", applying: str | None = None) -> Iterator[None]:
        """IMMEDIATE for writing. DEFERRED for reading: every read inside sees the same state of the database.

        Either way the whole database is checked first, in the same transaction, so nothing can change in between.
        applying is the operation whose change is committed. Its state is unknown from just before COMMIT, not only
        after an error: whatever happens then, even Ctrl+C, cannot pass for an answer.
        """
        if self._db.in_transaction:
            # A failed ROLLBACK. On Linux even looking at the file now would drop the lock of that transaction
            raise OpenOperation("прежняя запись не завершена. Закройте ATM и запустите его снова")
        self._check_files()
        self._db.execute(f"BEGIN {mode}")
        try:
            check_database(self._db)
            yield
            if applying:
                self.recent[applying] = replace(self.recent[applying], state=None)
            self._db.execute("COMMIT")
        except BaseException:
            if self._db.in_transaction:
                self._db.execute("ROLLBACK")
                if applying:  # only this window could have applied it
                    self.recent[applying] = replace(self.recent[applying], state=State.INTENT)
            raise

    # Operations

    def _intend(self, kind: Kind, subject: str, check: Callable[[], Task | None], project_id: int | None = None,
                task_id: int | None = None) -> Operation:
        """The first transaction. It changes nothing but the list of operations.

        check refuses a request that cannot succeed, and returns the task if the request is about an existing one.
        """
        operation = Operation(secrets.token_hex(16), kind, clean(subject), State.INTENT, project_id, task_id)
        try:
            with self._transaction():
                task = check()
                if task:
                    operation = replace(operation, subject=clean(task.title), project_id=task.project_id)
                found = self._db.execute(f"{OPERATION} WHERE state = 'intent'").fetchone()
                if found or not all(each.settled for each in self.recent.values()):
                    raise OpenOperation("есть незавершённая операция"
                                        + (f" {found['token'][:8]} («{found['subject']}»)" if found else "")
                                        + ". Пока она не разобрана, ничего нельзя менять")
                self._add_intent(operation)
                self.recent[operation.token] = operation
        except BaseException as error:
            self._settle_after(error, operation.token)
            raise
        return operation

    def _add_intent(self, operation: Operation) -> None:
        self._db.execute(
            "INSERT INTO operations(token, kind, subject, state, project_id, task_id) VALUES(?, ?, ?, 'intent', ?, ?)",
            (operation.token, operation.kind.value, operation.subject, operation.project_id, operation.task_id))

    def _apply(self, operation: Operation, change: Callable[[], tuple[T, Operation]]) -> T:
        """The second transaction: the change itself, only if the intent is still open.

        The returned record is read before COMMIT, and nothing is read after it.
        """
        token, outcome = operation.token, None
        self._outcome = None  # one attempt: after an error only the fence may touch the operation
        try:
            with self._transaction(applying=token):
                if not self._db.execute("SELECT 1 FROM operations WHERE token = ? AND state = 'intent'",
                                        (token,)).fetchone():
                    raise OpenOperation("операцию закрыло другое окно ATM")
                record, done = change()
                if self._db.execute(
                        "UPDATE operations SET state = 'applied', project_id = ?, task_id = ?, event_id = ?"
                        " WHERE token = ? AND state = 'intent'",
                        (done.project_id, done.task_id, done.event_id, token)).rowcount != 1:
                    raise RuntimeError("операция не отмечена выполненной")
                if operation.kind is Kind.START:
                    outcome = Operation(secrets.token_hex(16), Kind.OUTCOME, operation.subject, State.INTENT,
                                        done.project_id, done.task_id)
                    self._add_intent(outcome)
                    self.recent[outcome.token] = outcome
            self.recent[token] = replace(done, state=State.APPLIED)
            self._outcome = outcome and outcome.token
            if done.event_id:
                self._own.add(done.event_id)
        except BaseException as error:
            self._settle_after(error, token, outcome and outcome.token)
            raise
        return record

    def _settle_after(self, error: BaseException, *tokens: str | None) -> None:
        """One attempt right after an error. If it fails too, the operation stays open until settle() succeeds."""
        try:
            self.settle(tokens)
        except Exception as problem:
            error.add_note(f"Операция не разобрана: {problem}")

    def settle(self, tokens: tuple[str | None, ...] | None = None) -> None:
        """The fence, for the operations of this window: find out how they ended, and close those that did not.

        Whoever gets the write lock first decides. Repeating it changes nothing.
        """
        waiting = [each for each in self.recent.values()
                   if not each.settled and (tokens is None or each.token in tokens)]
        if not waiting:
            return
        found = {}
        with self._transaction():
            for each in waiting:
                self._db.execute("UPDATE operations SET state = 'abandoned' WHERE token = ? AND state = 'intent'",
                                 (each.token,))
                row = self._db.execute(f"{OPERATION} WHERE token = ?", (each.token,)).fetchone()
                # Without a record the first transaction was never committed, so the second one never began
                found[each.token] = read_operation(row) if row else replace(each, state=State.ABANDONED)
        self.recent.update(found)
        self._own.update(each.event_id for each in found.values() if each.event_id)
        if self._outcome in found:  # the simulation itself was interrupted before its outcome was tried
            self._outcome = None

    def adopt(self, operation: Operation) -> None:
        """Take over an operation that another window or an earlier run has left open. settle() then closes it."""
        self.recent[operation.token] = replace(operation, state=None)

    def forget_settled(self) -> None:
        self.recent = {token: each for token, each in self.recent.items() if not each.settled}

    def acknowledge(self, tokens: list[str]) -> None:
        """The user has seen how these ended. Until this is saved, they are shown again."""
        with self._transaction():
            for token in tokens:
                self._db.execute("UPDATE operations SET acknowledged = 1"
                                 " WHERE token = ? AND state <> 'intent' AND acknowledged = 0", (token,))
        for token in tokens:
            self.recent.pop(token, None)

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
            new = self._db.execute("INSERT INTO projects(name, created_at) VALUES(?, ?)", (name, now())).lastrowid
            return (Project(**self._db.execute("SELECT * FROM projects WHERE id = ?", (new,)).fetchone()),
                    replace(operation, project_id=new))

        return self._apply(operation, change)

    def projects(self) -> list[Project]:
        return [read_project(row) for row in self._db.execute("SELECT * FROM projects ORDER BY id")]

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
            moment = now()
            new = self._db.execute(
                "INSERT INTO tasks(project_id, title, description, status, created_at, updated_at)"
                " VALUES(?, ?, ?, ?, ?, ?)",
                (project_id, title, description, Status.CREATED.value, moment, moment)).lastrowid
            event = self._add_event(new, moment, None, Status.CREATED, "Задача создана")
            return self.task(new), replace(operation, task_id=new, event_id=event, result=Status.CREATED)

        return self._apply(operation, change)

    def change(self, task_id: int, to: Status, note: str, *, assignee: str | None = None, result: str | None = None,
               error: str | None = None) -> Task:
        """Move a task to another status and record the event. The current status is read inside the transaction.

        The outcome of a simulation uses the operation that was recorded together with its start.
        """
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
            self._db.execute(
                "UPDATE tasks SET status = ?, assignee = coalesce(?, assignee), result = ?, error = ?, updated_at = ?"
                " WHERE id = ?", (to.value, assignee, result, error, moment, task_id))
            event = self._add_event(task_id, moment, current, to, note)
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

    def _add_event(self, task_id: int, at: str, before: Status | None, after: Status, note: str) -> int:
        return self._db.execute(
            "INSERT INTO events(task_id, at, from_status, to_status, note) VALUES(?, ?, ?, ?, ?)",
            (task_id, at, before.value if before else None, after.value, note)).lastrowid

    def _last_event(self) -> int:
        return self._db.execute("SELECT coalesce(max(id), 0) FROM events").fetchone()[0]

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
            operations = [read_operation(row) for row in
                          self._db.execute(f"{OPERATION} WHERE acknowledged = 0 ORDER BY operations.id")]
            seen = self._last_event()
        self._seen = seen
        return Snapshot(projects, project, tasks, task, events, operations)
