
import secrets
import time

from dataclasses import dataclass
from authentication import check_card, normalize_uid


@dataclass
class PendingConfirmation:
    confirmation_id: str
    user_id: int
    uid: str
    expires_at: float


class CardConfirmationService:

    def __init__(self, users, timeout=60, clock=time.monotonic):
        self.users = users
        self.timeout = timeout
        self.clock = clock
        self.pending = {}

    def start_confirmation(self, station_id, uid):

        # Yeni kart okutuldugunda eski istek iptal edilir.
        self.pending.pop(station_id, None)

        result = check_card(uid, self.users)

        if result != "CARD_RECOGNIZED":
            return result, None

        uid = normalize_uid(uid)
        user = self.users[uid]

        # Tahmin edilmesi zor, benzersiz onay kodu.
        confirmation_id = secrets.token_urlsafe(32)

        confirmation = PendingConfirmation(
            confirmation_id=confirmation_id,
            user_id=user.user_id,
            uid=uid,
            expires_at=self.clock() + self.timeout
        )

        self.pending[station_id] = confirmation

        return "CONFIRMATION_REQUIRED", confirmation_id

    def confirm(
        self,
        station_id,
        confirmation_id,
        authenticated_user_id
    ):

        confirmation = self.pending.get(station_id)

        if confirmation is None:
            return "NO_PENDING_CONFIRMATION"

        # Onay suresi kontrolu.
        if self.clock() >= confirmation.expires_at:
            self.pending.pop(station_id, None)
            return "CONFIRMATION_EXPIRED"

        # Onay kodu kontrolu.
        if confirmation_id != confirmation.confirmation_id:
            return "INVALID_CONFIRMATION"

        # Uygulama hesabi ile kart sahibini karsilastir.
        if authenticated_user_id != confirmation.user_id:
            return "USER_MISMATCH"

        # Kullanici hesabini tekrar kontrol et.
        result = check_card(confirmation.uid, self.users)

        if result != "CARD_RECOGNIZED":
            self.pending.pop(station_id, None)
            return result

        user = self.users[confirmation.uid]

        if user.user_id != confirmation.user_id:
            self.pending.pop(station_id, None)
            return "CARD_OWNER_CHANGED"

        # Basarili onay tekrar kullanilamaz.
        self.pending.pop(station_id, None)

        return "CARD_CONFIRMED"
