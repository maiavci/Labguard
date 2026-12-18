
from dataclasses import dataclass, replace
from threading import Lock

from authentication import normalize_uid
from equipment_authorization import Equipment

from weight_validation import (
    validate_weight,
    is_valid_number
)


@dataclass(frozen=True)
class PendingTransaction:

    session_id: str
    user_id: int
    equipment_uid: str
    equipment_snapshot: Equipment
    action: str
    weight_before: float


class EquipmentTransactionService:

    def __init__(self, authorization_service):

        self.authorization = authorization_service
        self.sessions = authorization_service.session_service
        self.equipment = authorization_service.equipment

        self._pending = {}
        self._review_required = set()
        self._lock = Lock()

    def _mark_for_review(self, station_id):

        self._pending.pop(station_id, None)
        self._review_required.add(station_id)

    def _refresh_pending(self, station_id):

        pending = self._pending.get(station_id)

        if pending is None:
            return

        result = self.sessions.validate_session(
            station_id,
            pending.session_id,
            pending.user_id
        )

        if result != "SESSION_VALID":
            self._mark_for_review(station_id)

    def needs_review(self, station_id):

        with self._lock:

            self._refresh_pending(station_id)

            return station_id in self._review_required

    def begin(
        self,
        station_id,
        session_id,
        authenticated_user_id,
        equipment_uid,
        action,
        weight_before,
        *,
        stable
    ):

        with self._lock:

            self._refresh_pending(station_id)

            # Cozulmemis fiziksel islem kontrolu.
            if station_id in self._review_required:
                return "REVIEW_REQUIRED"

            # Ayni anda yalnizca bir islem yapilabilir.
            if station_id in self._pending:
                return "TRANSACTION_PENDING"

            # Kullanici ve ekipman yetkilendirmesi.
            result = self.authorization.authorize(
                station_id,
                session_id,
                authenticated_user_id,
                equipment_uid,
                action
            )

            if result not in (
                "BORROW_AUTHORIZED",
                "RETURN_AUTHORIZED"
            ):
                return result

            equipment_uid = normalize_uid(equipment_uid)

            item = self.equipment[equipment_uid]

            # Ekipman agirligi kontrolu.
            if not is_valid_number(item.expected_weight):
                return "INVALID_EXPECTED_WEIGHT"

            if item.expected_weight <= 0:
                return "INVALID_EXPECTED_WEIGHT"

            # Dolabin baslangic agirligi.
            if not is_valid_number(weight_before):
                return "INVALID_WEIGHT_READING"

            if weight_before < 0:
                return "INVALID_WEIGHT_READING"

            if stable is not True:
                return "UNSTABLE_WEIGHT"

            # Islem oncesi bilgileri sakla.
            self._pending[station_id] = PendingTransaction(
                session_id=session_id,
                user_id=authenticated_user_id,
                equipment_uid=equipment_uid,
                equipment_snapshot=item,
                action=action,
                weight_before=weight_before
            )

            return "TRANSACTION_STARTED"

    def finish(
        self,
        station_id,
        session_id,
        authenticated_user_id,
        weight_after,
        *,
        stable
    ):

        with self._lock:

            pending = self._pending.get(station_id)

            if pending is None:
                return "NO_PENDING_TRANSACTION"

            # Islem sahibini kontrol et.
            if session_id != pending.session_id:
                return "INVALID_SESSION"

            if authenticated_user_id != pending.user_id:
                return "USER_MISMATCH"

            # Yetkilendirmeyi yeniden kontrol et.
            result = self.authorization.authorize(
                station_id,
                session_id,
                authenticated_user_id,
                pending.equipment_uid,
                pending.action
            )

            if result not in (
                "BORROW_AUTHORIZED",
                "RETURN_AUTHORIZED"
            ):
                self._mark_for_review(station_id)
                return result

            item = self.equipment[pending.equipment_uid]

            # Islem sirasinda ekipman kaydi degismis mi?
            if item != pending.equipment_snapshot:
                self._mark_for_review(station_id)
                return "EQUIPMENT_STATE_CHANGED"

            # Dolabin toplam agirlik degisimini dogrula.
            result = validate_weight(
                action=pending.action,
                expected_weight=item.expected_weight,
                weight_before=pending.weight_before,
                weight_after=weight_after,
                stable=stable
            )

            if result != "WEIGHT_VERIFIED":
                self._mark_for_review(station_id)
                return result

            # Tek kullanimlik oturumu tuket.
            result = self.sessions.consume_session(
                station_id,
                session_id,
                authenticated_user_id
            )

            if result != "SESSION_CONSUMED":
                self._mark_for_review(station_id)
                return result

            # Tum kontroller basariliysa stok guncellenir.
            if pending.action == "BORROW":

                self.equipment[pending.equipment_uid] = replace(
                    item,
                    borrowed_by=authenticated_user_id
                )

                final_result = "BORROW_COMPLETED"

            else:

                self.equipment[pending.equipment_uid] = replace(
                    item,
                    borrowed_by=None
                )

                final_result = "RETURN_COMPLETED"

            self._pending.pop(station_id, None)

            return final_result
