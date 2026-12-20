
import unittest

from dataclasses import replace

from authentication import User
from transaction_session import TransactionSessionService

from equipment_authorization import (
    Equipment,
    EquipmentAuthorizationService
)


class TestEquipmentAuthorization(unittest.TestCase):

    def setUp(self):

        self.user_uid = "A3:7B:21:09"
        self.equipment_uid = "04:A2:91:B3:72:80:01"
        self.station = "LAB-01"
        self.current_time = 1000

        self.users = {
            self.user_uid: User(
                user_id=1,
                name="Test User"
            )
        }

        self.session_service = TransactionSessionService(
            users=self.users,
            clock=lambda: self.current_time
        )

        result, confirmation_id = (
            self.session_service.start_confirmation(
                self.station,
                self.user_uid
            )
        )

        self.assertEqual(result, "CONFIRMATION_REQUIRED")

        result, self.session_id = (
            self.session_service.confirm_and_create_session(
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

        self.service = EquipmentAuthorizationService(
            equipment=self.equipment,
            session_service=self.session_service
        )

    def update_equipment(self, **changes):

        self.equipment[self.equipment_uid] = replace(
            self.equipment[self.equipment_uid],
            **changes
        )

    def authorize(self, action="BORROW", **changes):

        params = {
            "station_id": self.station,
            "session_id": self.session_id,
            "authenticated_user_id": 1,
            "equipment_uid": self.equipment_uid,
            "action": action
        }

        params.update(changes)

        return self.service.authorize(**params)

    def test_authorized_borrow(self):

        self.assertEqual(
            self.authorize(),
            "BORROW_AUTHORIZED"
        )

    def test_unknown_equipment(self):

        self.assertEqual(
            self.authorize(equipment_uid="FF:FF:FF:FF"),
            "UNKNOWN_EQUIPMENT"
        )

    def test_invalid_equipment_uid(self):

        self.assertEqual(
            self.authorize(equipment_uid="INVALID"),
            "INVALID_EQUIPMENT_UID"
        )

    def test_unauthorized_equipment(self):

        self.update_equipment(
            authorized_user_ids=frozenset({2})
        )

        self.assertEqual(
            self.authorize(),
            "ACCESS_DENIED"
        )

    def test_equipment_in_maintenance(self):

        self.update_equipment(maintenance=True)

        self.assertEqual(
            self.authorize(),
            "EQUIPMENT_IN_MAINTENANCE"
        )

    def test_already_borrowed(self):

        self.update_equipment(borrowed_by=2)

        self.assertEqual(
            self.authorize(),
            "EQUIPMENT_ALREADY_BORROWED"
        )

    def test_authorized_return(self):

        self.update_equipment(borrowed_by=1)

        self.assertEqual(
            self.authorize("RETURN"),
            "RETURN_AUTHORIZED"
        )

    def test_return_other_users_equipment(self):

        self.update_equipment(borrowed_by=2)

        self.assertEqual(
            self.authorize("RETURN"),
            "RETURN_NOT_ALLOWED"
        )

    def test_return_unborrowed_equipment(self):

        self.assertEqual(
            self.authorize("RETURN"),
            "EQUIPMENT_NOT_BORROWED"
        )

    def test_wrong_equipment_station(self):

        self.update_equipment(station_id="LAB-02")

        self.assertEqual(
            self.authorize(),
            "WRONG_EQUIPMENT_STATION"
        )

    def test_invalid_session(self):

        self.assertEqual(
            self.authorize(session_id="invalid-token"),
            "INVALID_SESSION"
        )

    def test_expired_session(self):

        self.current_time += 121

        self.assertEqual(
            self.authorize(),
            "SESSION_EXPIRED"
        )

    def test_wrong_user(self):

        self.assertEqual(
            self.authorize(authenticated_user_id=99),
            "USER_MISMATCH"
        )

    def test_invalid_action(self):

        self.assertEqual(
            self.authorize("DELETE"),
            "INVALID_ACTION"
        )

    def test_return_during_maintenance(self):

        self.update_equipment(
            borrowed_by=1,
            maintenance=True
        )

        self.assertEqual(
            self.authorize("RETURN"),
            "RETURN_AUTHORIZED"
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
