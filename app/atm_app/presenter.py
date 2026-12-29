"""Showing the results of operations, and marking as seen only what was really shown.

A report says what should be on the screen. A receipt says that ATM has written exactly this text there and has read
the same text back while the window was visible. Nobody can know whether a person has read it, and nothing here claims
that. All this protects against mistakes in ATM. Other code in the same process can get around it: Python has no
private memory.
"""
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from .model import Operation

if TYPE_CHECKING:
    from .store import Store

# Control, direction and other invisible characters. A text field may change or drop them, and then the text that is
# read back would never be the same
HIDDEN = re.compile("[\x00-\x1f\x7f-\x9f\xad\u061c\u180e\u200b\u200e\u200f\u2028-\u202e\u2060-\u206f"
                    "\ufeff\ufff9-\ufffb\ufffe\uffff\ud800-\udfff]")


def safe(text: str) -> str:
    """One line that every channel can show."""
    return HIDDEN.sub(" ", text)


class DisplayError(Exception):
    """The screen does not show the report, so nothing in it counts as shown."""


@dataclass(frozen=True)
class Line:
    """One line of a report, and the operations that it tells about. Its text must name each of them."""
    text: str
    operations: tuple[Operation, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "text", safe(self.text))
        for each in self.operations:
            if each.token[:8] not in self.text:
                raise ValueError(f"строка не называет операцию {each.token[:8]}")


@dataclass(frozen=True)
class Report:
    """What the window tells about the last action. saved is None if the message is not about a write."""
    lines: tuple[Line, ...]
    good: bool = True
    saved: bool | None = None  # True as soon as anything is, may be or is still about to be saved: do not repeat it

    @classmethod
    def plain(cls, text: str, good: bool = True, saved: bool | None = None) -> "Report":
        return cls(tuple(Line(line) for line in text.split("\n")), good, saved)

    @property
    def text(self) -> str:
        return "\n".join(line.text for line in self.lines)

    @property
    def results(self) -> tuple[Operation, ...]:
        """The final ones. What is open or unknown can be shown, but never marked as seen."""
        return tuple(each for line in self.lines for each in line.operations if each.settled)


@dataclass(frozen=True, eq=False)
class Receipt:
    """The report was on the screen. Only the object that a Presenter has made is good, not an equal one.

    It is only a name for that showing. What counts is what the presenter itself remembers about it.
    """
    report: Report
    showing: int


class Surface(Protocol):
    """The place where reports are shown."""

    def show(self, text: str, good: bool) -> None: ...

    def read(self) -> str: ...

    def visible(self) -> bool: ...

    def changes(self) -> int:
        """A number that grows whenever the text has been changed or hidden, also if it is back again now.

        Only as far as the surface can notice it.
        """


@dataclass(frozen=True)
class Showing:
    """What a presenter remembers about the last complete showing. It believes nothing that a receipt says."""
    receipt: Receipt
    report: Report
    number: int
    text: str
    results: tuple[Operation, ...]
    surface: Surface
    changes: int


class Presenter:
    """Store.presenter() makes the only one of a store."""

    def __init__(self, store: "Store", surface: Surface) -> None:
        self._store, self._surface = store, surface
        self._count = 0
        self._last: Showing | None = None  # None as soon as anything about it is in doubt

    def show(self, report: Report) -> Receipt | None:
        """Write the report and read it back. DisplayError if it is not there completely.

        None if it is complete but the window is hidden: then it has to be shown again when the window appears.
        """
        self._last = None
        self._count += 1
        text, results, surface = report.text, report.results, self._surface
        surface.show(text, report.good)
        changes = surface.changes()
        if surface.read() != text:
            raise DisplayError("сообщение показано не полностью")
        if not surface.visible():
            return None
        receipt = Receipt(report, self._count)
        self._last = Showing(receipt, report, self._count, text, results, surface, changes)
        return receipt

    def check(self, receipt: Receipt | None) -> None:
        """DisplayError unless this is the last report and it has been on the screen, unchanged, ever since.

        After any failure the receipt is worth nothing, even if the text comes back: the report must be shown again.
        """
        last = self._last
        if last is None or receipt is not last.receipt:
            raise DisplayError("это не последний показанный отчёт")
        self._last = None  # until everything below has succeeded; not even Ctrl+C may leave it valid
        if receipt.report is not last.report or receipt.showing != last.number:
            raise DisplayError("отчёт подменён другим")
        try:
            there = (self._surface is last.surface and last.surface.visible() and last.surface.read() == last.text
                     and last.surface.changes() == last.changes)
        except Exception as error:
            raise DisplayError("не удалось проверить, что показано на экране") from error
        if not there:
            raise DisplayError("отчёта на экране уже нет, или его меняли либо скрывали")
        self._last = last

    def acknowledge(self, receipt: Receipt | None) -> None:
        """Mark the final results of the report as seen. Any other error than DisplayError is about the database."""
        self.check(receipt)
        last, self._last = self._last, None
        if last.results:
            self._store._mark_seen(last.results)
        self._last = last
