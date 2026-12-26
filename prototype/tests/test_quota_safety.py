from datetime import datetime, timedelta, timezone, tzinfo

from atm_proto.models import (RECOVERY_UNKNOWN, Availability, EmulatorResult, PauseReason, Quota, Role, Status,
                              UnorderedQuota)
from atm_proto.orchestrator import Orchestrator

from .support import NOW, Counting, StoreCase, quota

BLOCKED = (Availability.CONFIRMED_EXHAUSTED, Availability.SUSPECTED_EXHAUSTED, Availability.UNKNOWN)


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

    def test_blocked_dispatch_never_calls_an_emulator(self):
        for role in Role:
            for availability in (*BLOCKED, None):
                with self.subTest(role=role.value, availability=availability):
                    emulators = [Counting(EmulatorResult(True, "done"), each) for each in Role]
                    orchestrator = Orchestrator(self.store, emulators)
                    if availability:
                        orchestrator.set_quota(role, quota(availability))
                    self.assertIs(orchestrator.dispatch(self.new_task(role)).status, Status.PAUSED)
                    self.assertEqual([each.calls for each in emulators], [0, 0])

    def test_block_is_recorded_even_when_the_emulator_is_missing(self):
        for availability, reason in zip((*BLOCKED, None), ("CONFIRMED_EXHAUSTED", "SUSPECTED_EXHAUSTED",
                                                           "WAITING_FOR_QUOTA_POLICY", "WAITING_FOR_QUOTA_POLICY")):
            with self.subTest(availability=availability):
                claude = Counting(EmulatorResult(True, "done"))
                orchestrator = Orchestrator(self.store, [claude])
                if availability:
                    orchestrator.set_quota(Role.CODEX, quota(availability))
                task_id = self.new_task(Role.CODEX)
                orchestrator.dispatch(task_id)
                self.reopen()
                self.assertEqual(self.store.get_task(task_id).pause_reason.value, reason)
                details = self.store.events(task_id)[-1].details
                self.assertEqual(details["quota"]["availability"], (availability or Availability.UNKNOWN).value)
                self.assertEqual(claude.calls, 0)

    def test_older_or_unordered_observation_is_refused(self):
        available, exhausted = Availability.AVAILABLE, Availability.CONFIRMED_EXHAUSTED
        ahead = Quota(available, datetime.now(timezone.utc) + timedelta(days=1), "test fixture")
        for held, refused in ((quota(exhausted, 5), quota(available, 4)), (quota(exhausted, 5), quota(available, 5)),
                              (quota(exhausted, 5), quota(Availability.UNKNOWN, 5)),
                              (quota(available, 5), quota(exhausted, 4)), (quota(exhausted, 5), ahead)):
            with self.subTest(held=held.availability.value, refused=refused.availability.value):
                orchestrator = Orchestrator(self.store, [])
                orchestrator.set_quota(Role.CLAUDE, held)
                with self.assertRaises(UnorderedQuota):
                    orchestrator.set_quota(Role.CLAUDE, refused)
                self.assertEqual(orchestrator.quota(Role.CLAUDE), held)

    def test_newer_observation_or_a_block_at_the_same_time_is_accepted(self):
        orchestrator = Orchestrator(self.store, [])
        for step in (quota(Availability.AVAILABLE), quota(Availability.SUSPECTED_EXHAUSTED),
                     quota(Availability.SUSPECTED_EXHAUSTED), quota(Availability.AVAILABLE, 1)):
            orchestrator.set_quota(Role.CLAUDE, step)
            self.assertEqual(orchestrator.quota(Role.CLAUDE), step)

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
        orchestrator.set_quota(Role.CLAUDE, quota(Availability.AVAILABLE, 1))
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
        orchestrator.set_quota(Role.CLAUDE, passed)  # NOW is long past
        self.assertIs(orchestrator.dispatch(self.new_task()).status, Status.PAUSED)

    def test_wrong_types_are_rejected(self):
        exhausted, reset = Availability.CONFIRMED_EXHAUSTED, NOW + timedelta(hours=2)
        for flag in ("false", "true", 1, 0, None):
            with self.subTest(flag=flag), self.assertRaises(TypeError):
                quota(exhausted, reset_at=reset, reset_is_reliable=flag)
        for make in (lambda: quota("available"), lambda: Quota(exhausted, "2026-01-01", "test"),
                     lambda: Quota(exhausted, NOW, None), lambda: quota(exhausted, detail=None),
                     lambda: quota(exhausted, reset_at="2026-01-01")):
            with self.assertRaises(TypeError):
                make()

    def test_incomplete_observations_are_rejected(self):
        for make in (lambda: Quota(Availability.AVAILABLE, NOW, " "),
                     lambda: Quota(Availability.AVAILABLE, datetime(2026, 1, 1), "test"),
                     lambda: quota(Availability.AVAILABLE, reset_is_reliable=True),
                     lambda: quota(Availability.AVAILABLE, reset_at=datetime(2026, 1, 1))):
            with self.assertRaises(ValueError):
                make()


class FallBack(tzinfo):
    """UTC-4 until 02:00 on 2025-11-02, then the clock goes back one hour to UTC-5. Needs no timezone database."""

    def utcoffset(self, moment):
        wall = moment.replace(tzinfo=None, fold=0)
        repeated = datetime(2025, 11, 2, 1) <= wall < datetime(2025, 11, 2, 2)
        winter = moment.fold == 1 if repeated else wall >= datetime(2025, 11, 2, 2)
        return timedelta(hours=-5 if winter else -4)

    def dst(self, moment):
        return self.utcoffset(moment) + timedelta(hours=5)

    def tzname(self, moment):
        return "fall-back"


ZONE = FallBack()  # shared: Python compares wall clocks when both datetimes hold the same tzinfo object
EARLIER = datetime(2025, 11, 2, 1, 50, fold=0, tzinfo=ZONE)  # 05:50 UTC
LATER = datetime(2025, 11, 2, 1, 10, fold=1, tzinfo=ZONE)  # 06:10 UTC


class TimezoneTest(StoreCase):
    def observed(self, availability: Availability, at: datetime, **extra) -> Quota:
        return Quota(availability, at, "test fixture", **extra)

    def test_fixture_reproduces_the_wall_clock_trap(self):
        self.assertGreater(EARLIER, LATER)
        self.assertEqual(EARLIER.astimezone(timezone.utc), datetime(2025, 11, 2, 5, 50, tzinfo=timezone.utc))
        self.assertEqual(LATER.astimezone(timezone.utc), datetime(2025, 11, 2, 6, 10, tzinfo=timezone.utc))

    def test_stale_available_across_the_fold_is_refused_and_dispatch_stays_blocked(self):
        emulators = [Counting(EmulatorResult(True, "done"), role) for role in Role]
        orchestrator = Orchestrator(self.store, emulators)
        held = self.observed(Availability.CONFIRMED_EXHAUSTED, LATER)
        orchestrator.set_quota(Role.CLAUDE, held)
        with self.assertRaises(UnorderedQuota):
            orchestrator.set_quota(Role.CLAUDE, self.observed(Availability.AVAILABLE, EARLIER))
        self.assertIs(orchestrator.quota(Role.CLAUDE), held)
        task = orchestrator.dispatch(self.new_task())
        self.assertEqual((task.status, task.pause_reason), (Status.PAUSED, PauseReason.CONFIRMED_EXHAUSTED))
        self.assertEqual([emulator.calls for emulator in emulators], [0, 0])

    def test_newer_block_across_the_fold_is_accepted(self):
        orchestrator = Orchestrator(self.store, [])
        orchestrator.set_quota(Role.CLAUDE, self.observed(Availability.AVAILABLE, EARLIER))
        orchestrator.set_quota(Role.CLAUDE, self.observed(Availability.CONFIRMED_EXHAUSTED, LATER))
        self.assertIs(orchestrator.quota(Role.CLAUDE).availability, Availability.CONFIRMED_EXHAUSTED)

    def test_same_instant_in_another_zone_cannot_replace_a_block(self):
        orchestrator = Orchestrator(self.store, [])
        held = self.observed(Availability.CONFIRMED_EXHAUSTED, LATER)
        orchestrator.set_quota(Role.CLAUDE, held)
        for availability in (Availability.AVAILABLE, Availability.UNKNOWN):
            with self.subTest(availability=availability.value), self.assertRaises(UnorderedQuota):
                orchestrator.set_quota(Role.CLAUDE, self.observed(availability, LATER.astimezone(timezone.utc)))
        self.assertIs(orchestrator.quota(Role.CLAUDE), held)

    def test_future_check_uses_the_instant(self):
        west, now = timezone(timedelta(hours=-5)), datetime.now(timezone.utc)
        orchestrator = Orchestrator(self.store, [])
        with self.assertRaisesRegex(UnorderedQuota, "future"):
            orchestrator.set_quota(
                Role.CLAUDE, self.observed(Availability.AVAILABLE, (now + timedelta(hours=1)).astimezone(west)))
        orchestrator.set_quota(
            Role.CLAUDE, self.observed(Availability.AVAILABLE, (now - timedelta(minutes=1)).astimezone(west)))
        self.assertIs(orchestrator.quota(Role.CLAUDE).availability, Availability.AVAILABLE)

    def test_countdown_across_the_fold_uses_elapsed_time(self):
        limit = self.observed(Availability.CONFIRMED_EXHAUSTED, EARLIER, reset_at=LATER, reset_is_reliable=True)
        for now in (EARLIER, EARLIER.astimezone(timezone.utc)):
            with self.subTest(now=now.isoformat()):
                self.assertEqual(limit.time_to_reset(now), timedelta(minutes=20))
                self.assertEqual(limit.recovery_text(now), "Reset in 0:20:00")
        with self.assertRaises(ValueError):
            limit.time_to_reset(EARLIER.replace(tzinfo=None))

    def test_expired_reset_across_the_fold_stays_blocked(self):
        limit = self.observed(Availability.CONFIRMED_EXHAUSTED, EARLIER, reset_at=EARLIER, reset_is_reliable=True)
        self.assertEqual(limit.time_to_reset(LATER), timedelta(0))
        self.assertEqual(limit.recovery_text(LATER), "Reset time reached; availability not confirmed")
        orchestrator = Orchestrator(self.store, [Counting(EmulatorResult(True, "done"))])
        orchestrator.set_quota(Role.CLAUDE, limit)
        self.assertIs(orchestrator.dispatch(self.new_task()).status, Status.PAUSED)
