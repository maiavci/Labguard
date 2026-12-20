
import unittest

from datetime import datetime, timedelta, timezone

from authentication import User
from transaction_session import TransactionSessionService


class TestTransactionSession(unittest.TestCase):

    def setUp(self):

        self.uid = "A3:7B:21:09"
        self.station = "LAB-01"
        self.current_time = 1000

        self.users = {
            self.uid: User(
                user_id=1,
                name="Test User"
            )
        }

        self.service = TransactionSessionService(
            users=self.users,
            timeout=120,
            clock=lambda: self.current_time
        )

    def start_confirmation(self):

        result, confirmation_id = (
            self.service.start_confirmation(
                self.station,
                self.uid
            )
        )

        self.assertEqual(
            result,
            "CONFIRMATION_REQUIRED"
        )

        return confirmation_id

    def create_session(self):

        confirmation_id = self.start_confirmation()

        result, session_id = (
            self.service.confirm_and_create_session(
                self.station,
                confirmation_id,
                1
            )
        )

        self.assertEqual(
            result,
            "SESSION_CREATED"
        )

        self.assertIsNotNone(session_id)

        return session_id

    def test_successful_session(self):

        session_id = self.create_session()

        result = self.service.validate_session(
            self.station, session_id, 1
        )

        self.assertEqual(result, "SESSION_VALID")

    def test_session_without_confirmation(self):

        result, session_id = (
            self.service.confirm_and_create_session(
                self.station, "fake-token", 1
            )
        )

        self.assertEqual(
            result,
            "NO_PENDING_CONFIRMATION"
        )

        self.assertIsNone(session_id)

    def test_wrong_confirmation_user(self):

        confirmation_id = self.start_confirmation()

        result, session_id = (
            self.service.confirm_and_create_session(
                self.station, confirmation_id, 99
            )
        )

        self.assertEqual(result, "USER_MISMATCH")
        self.assertIsNone(session_id)

    def test_wrong_session_user(self):

        session_id = self.create_session()

        result = self.service.validate_session(
            self.station, session_id, 99
        )

        self.assertEqual(result, "USER_MISMATCH")

    def test_wrong_station(self):

        session_id = self.create_session()

        result = self.service.validate_session(
            "LAB-02", session_id, 1
        )

        self.assertEqual(result, "SESSION_NOT_FOUND")

    def test_invalid_session_token(self):

        self.create_session()

        result = self.service.validate_session(
            self.station, "invalid-token", 1
        )

        self.assertEqual(result, "INVALID_SESSION")

    def test_expired_session(self):

        session_id = self.create_session()

        self.current_time += 120

        result = self.service.validate_session(
            self.station, session_id, 1
        )

        self.assertEqual(result, "SESSION_EXPIRED")

    def test_expired_confirmation(self):

        confirmation_id = self.start_confirmation()

        self.current_time += 60

        result, session_id = (
            self.service.confirm_and_create_session(
                self.station, confirmation_id, 1
            )
        )

        self.assertEqual(
            result,
            "CONFIRMATION_EXPIRED"
        )

        self.assertIsNone(session_id)

    def test_consumed_session(self):

        session_id = self.create_session()

        first_result = self.service.consume_session(
            self.station, session_id, 1
        )

        second_result = self.service.consume_session(
            self.station, session_id, 1
        )

        self.assertEqual(
            first_result,
            "SESSION_CONSUMED"
        )

        self.assertEqual(
            second_result,
            "SESSION_NOT_FOUND"
        )

    def test_frozen_account_during_session(self):

        session_id = self.create_session()

        self.users[self.uid].frozen_until = (
            datetime.now(timezone.utc)
            + timedelta(days=10)
        )

        result = self.service.validate_session(
            self.station, session_id, 1
        )

        self.assertEqual(result, "ACCOUNT_FROZEN")

    def test_card_owner_changed(self):

        session_id = self.create_session()

        self.users[self.uid].user_id = 99

        result = self.service.validate_session(
            self.station, session_id, 1
        )

        self.assertEqual(result, "CARD_OWNER_CHANGED")

    def test_station_busy(self):

        self.create_session()

        result, confirmation_id = (
            self.service.start_confirmation(
                self.station,
                self.uid
            )
        )

        self.assertEqual(result, "STATION_BUSY")
        self.assertIsNone(confirmation_id)

    def test_new_session_after_expiration(self):

        old_session = self.create_session()

        self.current_time += 121

        new_session = self.create_session()

        self.assertNotEqual(
            old_session,
            new_session
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
