
import unittest
from datetime import datetime, timedelta, timezone

from authentication import User, check_card


class TestAuthentication(unittest.TestCase):

    def setUp(self):

        self.now = datetime.now(timezone.utc)

        self.users = {
            "A3:7B:21:09": User(
                user_id=1,
                name="Ali"
            ),

            "B4:8C:32:10": User(
                user_id=2,
                name="Test User 2",
                active=False
            ),

            "C5:9D:43:11": User(
                user_id=3,
                name="Test User 3",
                frozen_until=self.now + timedelta(days=10)
            ),

            "D6:AE:54:12": User(
                user_id=4,
                name="Test User 4",
                frozen_until=self.now - timedelta(days=1)
            )
        }

    def test_active_user(self):
        result = check_card(
            "A3:7B:21:09", self.users, self.now
        )
        self.assertEqual(result, "CARD_RECOGNIZED")

    def test_unknown_card(self):
        result = check_card(
            "FF:FF:FF:FF", self.users, self.now
        )
        self.assertEqual(result, "UNKNOWN_CARD")

    def test_disabled_account(self):
        result = check_card(
            "B4:8C:32:10", self.users, self.now
        )
        self.assertEqual(result, "ACCOUNT_DISABLED")

    def test_frozen_account(self):
        result = check_card(
            "C5:9D:43:11", self.users, self.now
        )
        self.assertEqual(result, "ACCOUNT_FROZEN")

    def test_expired_freeze(self):
        result = check_card(
            "D6:AE:54:12", self.users, self.now
        )
        self.assertEqual(result, "CARD_RECOGNIZED")

    def test_invalid_uid(self):
        result = check_card(
            "INVALID", self.users, self.now
        )
        self.assertEqual(result, "INVALID_UID")

    def test_lowercase_uid(self):
        result = check_card(
            "a3:7b:21:09", self.users, self.now
        )
        self.assertEqual(result, "CARD_RECOGNIZED")


if __name__ == "__main__":
    unittest.main(verbosity=2)
