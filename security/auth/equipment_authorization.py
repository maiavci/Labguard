
from dataclasses import dataclass, field
from typing import Optional, FrozenSet

from authentication import normalize_uid


@dataclass(frozen=True)
class Equipment:

    equipment_id: int
    name: str
    station_id: str
    expected_weight: float

    authorized_user_ids: FrozenSet[int] = field(
        default_factory=frozenset
    )

    borrowed_by: Optional[int] = None
    maintenance: bool = False


class EquipmentAuthorizationService:

    def __init__(self, equipment, session_service):

        self.equipment = equipment
        self.session_service = session_service

    def authorize(
        self,
        station_id,
        session_id,
        authenticated_user_id,
        equipment_uid,
        action
    ):

        # 1. Guvenli islem oturumunu kontrol et.
        session_result = self.session_service.validate_session(
            station_id,
            session_id,
            authenticated_user_id
        )

        if session_result != "SESSION_VALID":
            return session_result

        # 2. Islem tipini kontrol et.
        if action not in ("BORROW", "RETURN"):
            return "INVALID_ACTION"

        # 3. Ekipman UID degerini kontrol et.
        equipment_uid = normalize_uid(equipment_uid)

        if equipment_uid is None:
            return "INVALID_EQUIPMENT_UID"

        # 4. Ekipman kaydini kontrol et.
        item = self.equipment.get(equipment_uid)

        if item is None:
            return "UNKNOWN_EQUIPMENT"

        # 5. Istasyon kontrolu.
        if item.station_id != station_id:
            return "WRONG_EQUIPMENT_STATION"

        # 6. Odunc alma kontrolleri.
        if action == "BORROW":

            if authenticated_user_id not in item.authorized_user_ids:
                return "ACCESS_DENIED"

            if item.maintenance:
                return "EQUIPMENT_IN_MAINTENANCE"

            if item.borrowed_by is not None:
                return "EQUIPMENT_ALREADY_BORROWED"

            return "BORROW_AUTHORIZED"

        # 7. Iade kontrolleri.
        if item.borrowed_by is None:
            return "EQUIPMENT_NOT_BORROWED"

        if item.borrowed_by != authenticated_user_id:
            return "RETURN_NOT_ALLOWED"

        return "RETURN_AUTHORIZED"
