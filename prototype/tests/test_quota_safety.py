from datetime import datetime, timedelta

from atm_proto.models import RECOVERY_UNKNOWN, Availability, PauseReason, Quota, Role, Status

from .support import NOW, StoreCase, quota


class QuotaTest(StoreCase):
    def test_blocked_dispatch_keeps_the_task_unfinished(self):
        for availability, reason in (
                (Availability.CONFIRMED_EXHAUSTED, PauseReason.CONFIRMED_EXHAUSTED),
                (Availability.SUSPECTED_EXHAUSTED, PauseReason.SUSPECTED_EXHAUSTED),
                (Availability.UNKNOWN, PauseReason.WAITING_FOR_QUOTA_POLICY)):
            with self.subTest(availability=availability.value):
                task_id = self.new_task()
                self.orchestrator(availability=availability).dispatch(task_id)
                self.reopen()
                task = self.store.get_task(task_id)
                self.assertEqual((task.status, task.pause_reason, task.result), (Status.PAUSED, reason, None))
                self.assertEqual(self.path_of(task_id), ["queued", "paused"])
                details = self.store.events(task_id)[-1].details
                self.assertEqual(details["reason"], reason.value)
                self.assertEqual(details["quota"], quota(availability).as_dict())

    def test_missing_observation_is_unknown(self):
        orchestrator = self.orchestrator()
        self.assertIs(orchestrator.quota(Role.CODEX).availability, Availability.UNKNOWN)
        task = orchestrator.dispatch(self.new_task(Role.CODEX))
        self.assertIs(task.pause_reason, PauseReason.WAITING_FOR_QUOTA_POLICY)

    def test_agents_are_independent(self):
        orchestrator = self.orchestrator()
        orchestrator.set_quota(Role.CODEX, quota(Availability.CONFIRMED_EXHAUSTED))
        self.assertIs(orchestrator.dispatch(self.new_task(Role.CODEX)).status, Status.PAUSED)
        self.assertIs(orchestrator.dispatch(self.new_task(Role.CLAUDE)).status, Status.COMPLETED)

    def test_paused_task_runs_only_after_requeue_and_a_new_check(self):
        task_id = self.new_task()
        orchestrator = self.orchestrator(availability=Availability.CONFIRMED_EXHAUSTED)
        orchestrator.dispatch(task_id)
        self.store.requeue(task_id)
        self.assertIs(orchestrator.dispatch(task_id).status, Status.PAUSED)
        orchestrator.set_quota(Role.CLAUDE, quota(Availability.AVAILABLE))
        self.assertIs(self.store.get_task(task_id).status, Status.PAUSED)
        self.store.requeue(task_id)
        self.assertIs(orchestrator.dispatch(task_id).status, Status.COMPLETED)

    def test_countdown_needs_a_reliable_reset_time(self):
        exhausted, reset = Availability.CONFIRMED_EXHAUSTED, NOW + timedelta(hours=2)
        known = quota(exhausted, reset_at=reset, reset_is_reliable=True)
        self.assertEqual(known.time_to_reset(NOW), timedelta(hours=2))
        self.assertEqual(known.recovery_text(NOW), "Reset in 2:00:00")
        for unknown in (quota(exhausted), quota(exhausted, reset_at=reset), quota(Availability.UNKNOWN)):
            self.assertIsNone(unknown.time_to_reset(NOW))
            self.assertEqual(unknown.recovery_text(NOW), RECOVERY_UNKNOWN)

    def test_passed_reset_time_does_not_unblock(self):
        passed = quota(Availability.CONFIRMED_EXHAUSTED, reset_at=NOW, reset_is_reliable=True)
        self.assertEqual(passed.recovery_text(NOW + timedelta(days=1)), "Reset time reached; availability not confirmed")
        orchestrator = self.orchestrator()
        orchestrator.set_quota(Role.CLAUDE, passed)
        self.assertIs(orchestrator.dispatch(self.new_task()).status, Status.PAUSED)

    def test_incomplete_observations_are_rejected(self):
        for make in (lambda: Quota(Availability.AVAILABLE, NOW, " "),
                     lambda: Quota(Availability.AVAILABLE, datetime(2026, 1, 1), "test"),
                     lambda: quota(Availability.AVAILABLE, reset_is_reliable=True),
                     lambda: quota(Availability.AVAILABLE, reset_at=datetime(2026, 1, 1))):
            with self.assertRaises(ValueError):
                make()
