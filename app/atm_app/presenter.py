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


class Receipt:
    """The report was on the screen. Only the object that a Presenter has made is good, not an equal one."""

    def __init__(self, report: Report) -> None:
        self.report = report


class Surface(Protocol):
    """The place where reports are shown."""

    def show(self, text: str, good: bool) -> None: ...

    def read(self) -> str: ...

    def visible(self) -> bool: ...


class Presenter:
    """Store.presenter() makes the only one of a store."""

    def __init__(self, store: "Store", surface: Surface) -> None:
        self._store, self._surface = store, surface
        self._receipt: Receipt | None = None

    def show(self, report: Report) -> Receipt | None:
        """Write the report and read it back. DisplayError if it is not there completely.

        None if it is complete but the window is hidden: then it has to be shown again when the window appears.
        """
        self._receipt = None
        self._surface.show(report.text, report.good)
        if self._surface.read() != report.text:
            raise DisplayError("сообщение показано не полностью")
        if self._surface.visible():
            self._receipt = Receipt(report)
        return self._receipt

    def acknowledge(self, receipt: Receipt) -> None:
        """Mark the final results of the report as seen, if it is the last one and still on the screen."""
        if receipt is None or receipt is not self._receipt:
            raise DisplayError("это не последний показанный отчёт")
        if not self._surface.visible() or self._surface.read() != receipt.report.text:
            raise DisplayError("отчёта на экране уже нет")
        if receipt.report.results:
            self._store._mark_seen(receipt.report.results)
