"""Dispatches one task at a time to the emulator the task was assigned to. There is no fallback to another agent."""
from collections.abc import Iterable
from datetime import datetime, timezone

from .emulators import Emulator
from .models import (Availability, EmulatorResult, InvalidResult, InvalidTransition, MissingEmulator, PauseReason,
                     Quota, Role, Status, Task, UnorderedQuota)
from .store import Store

BLOCKS: dict[Availability, PauseReason | None] = {
    Availability.AVAILABLE: None,
    Availability.CONFIRMED_EXHAUSTED: PauseReason.CONFIRMED_EXHAUSTED,
    Availability.SUSPECTED_EXHAUSTED: PauseReason.SUSPECTED_EXHAUSTED,
    Availability.UNKNOWN: PauseReason.WAITING_FOR_QUOTA_POLICY,
}


class Orchestrator:
    def __init__(self, store: Store, emulators: Iterable[Emulator]) -> None:
        self._store = store
        self._emulators = {emulator.role: emulator for emulator in emulators}
        # Not persisted: an observation from before a restart is not evidence of the current state
        self._quotas: dict[Role, Quota] = {}

    def set_quota(self, role: Role, quota: Quota) -> None:
        """Accept only an observation known to be newer. At equal times a block is never replaced."""
        if quota.observed_at > datetime.now(timezone.utc):
            raise UnorderedQuota("observation time is in the future")
        held = self._quotas.get(role)
        if held and (quota.observed_at < held.observed_at or quota.observed_at == held.observed_at
                     and held.availability is not Availability.AVAILABLE and quota != held):
            raise UnorderedQuota("not newer than the observation already held")
        self._quotas[role] = quota

    def quota(self, role: Role) -> Quota:
        return self._quotas.get(role) or Quota(
            Availability.UNKNOWN, datetime.now(timezone.utc), "orchestrator", "no observation supplied")

    def dispatch(self, task_id: str) -> Task:
        """Run a queued task, or pause it when the quota does not clearly allow the run.

        An emulator error or invalid result marks the task failed and is raised again.
        """
        task = self._store.get_task(task_id)
        if task.status is not Status.QUEUED:
            raise InvalidTransition(f"only a queued task can be dispatched, not {task.status.value}")
        quota = self.quota(task.role)
        details: dict[str, object] = {"agent": task.role.value, "emulated": True, "quota": quota.as_dict()}
        block = BLOCKS[quota.availability]
        if block:
            return self._store.pause(task_id, block, details)
        emulator = self._emulators.get(task.role)
        if emulator is None:
            raise MissingEmulator(task.role.value)
        running, run = self._store._start(task_id, details)
        try:
            outcome = emulator.run(running)
            if type(outcome) is not EmulatorResult:
                raise InvalidResult(f"expected EmulatorResult, not {type(outcome).__name__}")
            outcome.check()
        except Exception as error:
            text = f"{type(error).__name__}: {error}".encode("utf-8", "backslashreplace").decode()
            self._store._finish(task_id, run, EmulatorResult(False, text))
            raise
        except BaseException:
            self._store._abandon(task_id)
            raise
        return self._store._finish(task_id, run, outcome)
