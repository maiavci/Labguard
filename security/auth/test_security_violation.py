
import unittest

from datetime import datetime, timedelta, timezone

from authentication import User, check_card
from security_violation import SecurityViolationService


class TestSecurityViolation(unittest.TestCase):

    def setUp(self):

        self.now = datetime(
            2026, 12, 17,
            tzinfo=timezone.utc
        )

        self.uid = "A3:7B:21:09"
        self.admin_id = 99

        self.users = {
            self.uid: User(
                user_id=1,
                name="Test User"
            ),
            "B4:8C:32:10": User(
                user_id=2,
                name="Second User"
            )
        }

        self.service = SecurityViolationService(
            users=self.users,
            admin_ids={self.admin_id},
            clock=lambda: self.now
        )

    def record(
        self,
        event_id="EVT-01",
        event_type="UNAUTHORIZED_REMOVAL",
        user_id=1
    ):

        return self.service.record_event(
            event_id=event_id,
            station_id="LAB-01",
            event_type=event_type,
            user_id=user_id
        )

    def confirm(
        self,
        event_id="EVT-01",
        admin_id=99,
        evidence="Verified test evidence"
    ):

        return self.service.confirm_violation(
            event_id,
            admin_id,
            evidence
        )

    def freeze_account(self):

        for i in range(3):

            event_id = f"FREEZE-{i}"

            self.record(event_id)

            result = self.confirm(event_id)

        self.assertEqual(result, "ACCOUNT_FROZEN")

    def test_first_violation(self):

        self.record()

        self.assertEqual(
            self.confirm(),
            "VIOLATION_RECORDED"
        )

        self.assertEqual(
            self.service.violation_count(1), 1
        )

    def test_second_violation(self):

        for i in range(2):

            event_id = f"EVT-{i}"

            self.record(event_id)
            self.confirm(event_id)

        self.assertEqual(
            self.service.violation_count(1), 2
        )

        self.assertIsNone(
            self.users[self.uid].frozen_until
        )

    def test_third_violation_freezes_account(self):

        self.freeze_account()

        self.assertEqual(
            self.users[self.uid].frozen_until,
            self.now + timedelta(days=10)
        )

        self.assertEqual(
            check_card(self.uid, self.users, self.now),
            "ACCOUNT_FROZEN"
        )

    def test_account_unfreezes_after_ten_days(self):

        self.freeze_account()

        self.now += timedelta(days=10)

        self.assertEqual(
            check_card(self.uid, self.users, self.now),
            "CARD_RECOGNIZED"
        )

    def test_duplicate_event(self):

        self.record()

        self.assertEqual(
            self.record(),
            "DUPLICATE_EVENT"
        )

    def test_duplicate_confirmation(self):

        self.record()
        self.confirm()

        self.assertEqual(
            self.confirm(),
            "ALREADY_CONFIRMED"
        )

        self.assertEqual(
            self.service.violation_count(1), 1
        )

    def test_sensor_error_is_not_violation(self):

        self.assertEqual(
            self.record(event_type="UNSTABLE_WEIGHT"),
            "INFORMATIONAL"
        )

        self.assertEqual(
            self.confirm(),
            "NOT_REVIEWABLE"
        )

        self.assertEqual(
            self.service.violation_count(1), 0
        )

    def test_weight_mismatch_requires_review(self):

        self.assertEqual(
            self.record(event_type="WEIGHT_MISMATCH"),
            "PENDING_REVIEW"
        )

        self.assertEqual(
            self.service.violation_count(1), 0
        )

    def test_unauthorized_admin(self):

        self.record()

        self.assertEqual(
            self.confirm(admin_id=50),
            "ADMIN_REQUIRED"
        )

    def test_evidence_required(self):

        self.record()

        self.assertEqual(
            self.confirm(evidence=""),
            "EVIDENCE_REQUIRED"
        )

    def test_unattributed_event(self):

        self.record(user_id=None)

        self.assertEqual(
            self.confirm(),
            "UNATTRIBUTED_EVENT"
        )

    def test_users_have_separate_counts(self):

        self.record("EVT-01", user_id=1)
        self.confirm("EVT-01")

        self.record("EVT-02", user_id=2)
        self.confirm("EVT-02")

        self.assertEqual(
            self.service.violation_count(1), 1
        )

        self.assertEqual(
            self.service.violation_count(2), 1
        )

    def test_freeze_is_not_extended(self):

        self.freeze_account()

        old_freeze = self.users[self.uid].frozen_until

        self.now += timedelta(days=1)

        self.record("NEW-EVENT")

        self.assertEqual(
            self.confirm("NEW-EVENT"),
            "ACCOUNT_ALREADY_FROZEN"
        )

        self.assertEqual(
            self.users[self.uid].frozen_until,
            old_freeze
        )

    def test_counter_resets_after_freeze(self):

        self.freeze_account()

        self.now += timedelta(days=10)

        self.record("NEW-EVENT")

        self.assertEqual(
            self.confirm("NEW-EVENT"),
            "VIOLATION_RECORDED"
        )

        self.assertEqual(
            self.service.violation_count(1), 1
        )

    def test_event_audit_record(self):

        self.record()
        self.confirm()

        event = self.service.get_event("EVT-01")

        self.assertEqual(event.status, "CONFIRMED")
        self.assertEqual(event.reviewed_by, 99)
        self.assertEqual(event.reviewed_at, self.now)
        self.assertEqual(
            event.evidence,
            "Verified test evidence"
        )

    def test_conflicting_event_id(self):

        self.record()

        self.assertEqual(
            self.record(user_id=2),
            "EVENT_ID_CONFLICT"
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
