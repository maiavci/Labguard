
import unittest

from datetime import datetime, timedelta, timezone
from authentication import User
from card_confirmation import CardConfirmationService


class TestCardConfirmation(unittest.TestCase):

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

        self.service = CardConfirmationService(
            users=self.users,
            timeout=60,
            clock=lambda: self.current_time
        )

    def start(self):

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

    def test_successful_confirmation(self):

        confirmation_id = self.start()

        result = self.service.confirm(
            self.station, confirmation_id, 1
        )

        self.assertEqual(result, "CARD_CONFIRMED")

    def test_wrong_user(self):

        confirmation_id = self.start()

        result = self.service.confirm(
            self.station, confirmation_id, 99
        )

        self.assertEqual(result, "USER_MISMATCH")

    def test_expired_confirmation(self):

        confirmation_id = self.start()

        self.current_time += 61

        result = self.service.confirm(
            self.station, confirmation_id, 1
        )

        self.assertEqual(result, "CONFIRMATION_EXPIRED")

    def test_invalid_confirmation_id(self):

        self.start()

        result = self.service.confirm(
            self.station, "invalid-token", 1
        )

        self.assertEqual(result, "INVALID_CONFIRMATION")

    def test_reused_confirmation(self):

        confirmation_id = self.start()

        self.service.confirm(
            self.station, confirmation_id, 1
        )

        result = self.service.confirm(
            self.station, confirmation_id, 1
        )

        self.assertEqual(
            result,
            "NO_PENDING_CONFIRMATION"
        )

    def test_unknown_card(self):

        result, confirmation_id = (
            self.service.start_confirmation(
                self.station, "FF:FF:FF:FF"
            )
        )

        self.assertEqual(result, "UNKNOWN_CARD")
        self.assertIsNone(confirmation_id)

    def test_account_frozen_after_scan(self):

        confirmation_id = self.start()

        self.users[self.uid].frozen_until = (
            datetime.now(timezone.utc)
            + timedelta(days=10)
        )

        result = self.service.confirm(
            self.station, confirmation_id, 1
        )

        self.assertEqual(result, "ACCOUNT_FROZEN")

    def test_wrong_station(self):

        confirmation_id = self.start()

        result = self.service.confirm(
            "LAB-02", confirmation_id, 1
        )

        self.assertEqual(
            result,
            "NO_PENDING_CONFIRMATION"
        )

    def test_new_scan_invalidates_old_request(self):

        old_id = self.start()
        new_id = self.start()

        self.assertNotEqual(old_id, new_id)

        result = self.service.confirm(
            self.station, old_id, 1
        )

        self.assertEqual(result, "INVALID_CONFIRMATION")

    def test_no_card_scanned(self):

        result = self.service.confirm(
            self.station, "fake-token", 1
        )

        self.assertEqual(
            result,
            "NO_PENDING_CONFIRMATION"
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
