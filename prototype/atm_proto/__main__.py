"""Demo: python -m atm_proto <new database file>"""
import argparse
from datetime import datetime, timezone
from pathlib import Path

from .emulators import ClaudeEmulator, CodexEmulator
from .models import Availability, Quota, Role
from .orchestrator import Orchestrator
from .store import Store


def main() -> None:
    parser = argparse.ArgumentParser(prog="atm_proto", description="ATM prototype demo. All agents are emulated.")
    parser.add_argument("database", type=Path, help="new database file in an existing folder")
    path = parser.parse_args().database
    if path.exists():
        parser.error(f"file already exists: {path}")
    store = Store(path)
    try:
        orchestrator = Orchestrator(store, [ClaudeEmulator(), CodexEmulator()])
        orchestrator.set_quota(Role.CLAUDE, Quota(Availability.AVAILABLE, datetime.now(timezone.utc), "demo fixture"))
        print("PROTOTYPE: agents and quota data are emulated")
        for role, title in ((Role.CLAUDE, "Synthetic change"), (Role.CODEX, "Synthetic review, no quota data")):
            task = orchestrator.dispatch(store.create_task(title, "Demo data", role).id)
            print(f"\n{task.title}: {task.status.value}", task.pause_reason.value if task.pause_reason else task.result)
            for event in store.events(task.id):
                print(f"  {event.at}  {event.from_status.value if event.from_status else '-'} -> {event.to_status.value}")
            if task.pause_reason:
                print(f"  {orchestrator.quota(role).recovery_text(datetime.now(timezone.utc))}")
    finally:
        store.close()


if __name__ == "__main__":
    main()
