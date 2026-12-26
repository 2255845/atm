import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from atm_proto.emulators import ClaudeEmulator, CodexEmulator
from atm_proto.models import Availability, Quota, Role
from atm_proto.orchestrator import Orchestrator
from atm_proto.store import Store

NOW = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)


def quota(availability: Availability, **extra) -> Quota:
    return Quota(availability, NOW, "test fixture", **extra)


class StoreCase(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "atm.db"
        self.open()
        self.addCleanup(lambda: self.store.close())

    def open(self) -> None:
        self.store = Store(self.path)

    def reopen(self) -> None:
        self.store.close()
        self.open()

    def new_task(self, role: Role = Role.CLAUDE) -> str:
        return self.store.create_task("Task", "Synthetic", role).id

    def orchestrator(self, claude=None, availability: Availability = Availability.AVAILABLE) -> Orchestrator:
        result = Orchestrator(self.store, [claude or ClaudeEmulator(), CodexEmulator()])
        result.set_quota(Role.CLAUDE, quota(availability))
        return result

    def path_of(self, task_id: str) -> list[str]:
        return [event.to_status.value for event in self.store.events(task_id)]
