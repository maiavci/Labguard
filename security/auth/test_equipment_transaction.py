
import unittest

from dataclasses import replace

from authentication import User
from transaction_session import TransactionSessionService

from equipment_authorization import (
    Equipment,
    EquipmentAuthorizationService
)

from equipment_transaction import EquipmentTransactionService


class TestEquipmentTransaction(unittest.TestCase):

    def setUp(self):

        self.station = "LAB-01"
        self.user_uid = "A3:7B:21:09"
        self.equipment_uid = "04:A2:91:B3:72:80:01"
        self.current_time = 1000

        self.users = {
            self.user_uid: User(
                user_id=1,
                name="Test User"
            )
        }

        self.sessions = TransactionSessionService(
            users=self.users,
            clock=lambda: self.current_time
        )

        result, confirmation_id = (
            self.sessions.start_confirmation(
                self.station,
                self.user_uid
            )
        )

        self.assertEqual(result, "CONFIRMATION_REQUIRED")

        result, self.session_id = (
            self.sessions.confirm_and_create_session(
                self.station,
                confirmation_id,
                1
            )
        )

        self.assertEqual(result, "SESSION_CREATED")

        self.equipment = {
            self.equipment_uid: Equipment(
                equipment_id=101,
                name="Multimetre",
                station_id=self.station,
                expected_weight=450.0,
                authorized_user_ids=frozenset({1})
            )
        }

        self.authorization = EquipmentAuthorizationService(
            equipment=self.equipment,
            session_service=self.sessions
        )

        self.service = EquipmentTransactionService(
            authorization_service=self.authorization
        )

    def begin(self, **changes):

        params = {
            "station_id": self.station,
            "session_id": self.session_id,
            "authenticated_user_id": 1,
            "equipment_uid": self.equipment_uid,
            "action": "BORROW",
            "weight_before": 1200.0,
            "stable": True
        }

        params.update(changes)

        return self.service.begin(**params)

    def finish(self, **changes):

        params = {
            "station_id": self.station,
            "session_id": self.session_id,
            "authenticated_user_id": 1,
            "weight_after": 750.0,
            "stable": True
        }

        params.update(changes)

        return self.service.finish(**params)

    def update_equipment(self, **changes):

        self.equipment[self.equipment_uid] = replace(
            self.equipment[self.equipment_uid],
            **changes
        )

    def test_successful_borrow(self):

        self.assertEqual(
            self.begin(),
            "TRANSACTION_STARTED"
        )

        self.assertEqual(
            self.finish(),
            "BORROW_COMPLETED"
        )

        self.assertEqual(
            self.equipment[self.equipment_uid].borrowed_by,
            1
        )

        self.assertEqual(
            self.sessions.validate_session(
                self.station, self.session_id, 1
            ),
            "SESSION_NOT_FOUND"
        )

    def test_successful_return(self):

        self.update_equipment(borrowed_by=1)

        self.assertEqual(
            self.begin(
                action="RETURN",
                weight_before=750
            ),
            "TRANSACTION_STARTED"
        )

        self.assertEqual(
            self.finish(weight_after=1200),
            "RETURN_COMPLETED"
        )

        self.assertIsNone(
            self.equipment[self.equipment_uid].borrowed_by
        )

    def test_weight_mismatch(self):

        self.begin()

        self.assertEqual(
            self.finish(weight_after=950),
            "WEIGHT_MISMATCH"
        )

        self.assertIsNone(
            self.equipment[self.equipment_uid].borrowed_by
        )

        self.assertTrue(
            self.service.needs_review(self.station)
        )

        self.assertEqual(
            self.begin(),
            "REVIEW_REQUIRED"
        )

    def test_invalid_initial_weight(self):

        self.assertEqual(
            self.begin(weight_before=float("nan")),
            "INVALID_WEIGHT_READING"
        )

        self.assertFalse(
            self.service.needs_review(self.station)
        )

    def test_unauthorized_equipment(self):

        self.update_equipment(
            authorized_user_ids=frozenset({2})
        )

        self.assertEqual(
            self.begin(),
            "ACCESS_DENIED"
        )

    def test_wrong_user(self):

        self.begin()

        self.assertEqual(
            self.finish(authenticated_user_id=99),
            "USER_MISMATCH"
        )

        self.assertFalse(
            self.service.needs_review(self.station)
        )

        self.assertEqual(
            self.finish(),
            "BORROW_COMPLETED"
        )

    def test_wrong_token(self):

        self.begin()

        self.assertEqual(
            self.finish(session_id="invalid-token"),
            "INVALID_SESSION"
        )

        self.assertEqual(
            self.finish(),
            "BORROW_COMPLETED"
        )

    def test_expired_session_during_transaction(self):

        self.begin()

        self.current_time += 121

        self.assertEqual(
            self.finish(),
            "SESSION_EXPIRED"
        )

        self.assertIsNone(
            self.equipment[self.equipment_uid].borrowed_by
        )

        self.assertTrue(
            self.service.needs_review(self.station)
        )

    def test_equipment_state_changed(self):

        self.begin()

        self.update_equipment(expected_weight=500)

        self.assertEqual(
            self.finish(),
            "EQUIPMENT_STATE_CHANGED"
        )

        self.assertTrue(
            self.service.needs_review(self.station)
        )

    def test_second_pending_transaction(self):

        self.assertEqual(
            self.begin(),
            "TRANSACTION_STARTED"
        )

        self.assertEqual(
            self.begin(),
            "TRANSACTION_PENDING"
        )

    def test_unstable_final_weight(self):

        self.begin()

        self.assertEqual(
            self.finish(stable=False),
            "UNSTABLE_WEIGHT"
        )

        self.assertIsNone(
            self.equipment[self.equipment_uid].borrowed_by
        )

        self.assertTrue(
            self.service.needs_review(self.station)
        )

    def test_repeated_finish(self):

        self.begin()
        self.finish()

        self.assertEqual(
            self.finish(),
            "NO_PENDING_TRANSACTION"
        )

    def test_no_pending_transaction(self):

        self.assertEqual(
            self.finish(),
            "NO_PENDING_TRANSACTION"
        )

    def test_no_weight_change(self):

        self.begin()

        self.assertEqual(
            self.finish(weight_after=1200),
            "NO_WEIGHT_CHANGE"
        )

        self.assertTrue(
            self.service.needs_review(self.station)
        )

        self.assertIsNone(
            self.equipment[self.equipment_uid].borrowed_by
        )

    def test_timeout_without_finish(self):

        self.begin()

        self.current_time += 121

        self.assertTrue(
            self.service.needs_review(self.station)
        )

        self.assertEqual(
            self.begin(),
            "REVIEW_REQUIRED"
        )

    def test_wrong_station(self):

        self.begin()

        self.assertEqual(
            self.finish(station_id="LAB-02"),
            "NO_PENDING_TRANSACTION"
        )

        self.assertEqual(
            self.finish(),
            "BORROW_COMPLETED"
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
