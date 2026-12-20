
import secrets
import time

from dataclasses import dataclass
from threading import Lock

from authentication import check_card
from card_confirmation import CardConfirmationService


@dataclass(frozen=True)
class TransactionSession:
    session_id: str
    user_id: int
    station_id: str
    uid: str
    expires_at: float


class TransactionSessionService:

    def __init__(
        self,
        users,
        timeout=120,
        clock=time.monotonic
    ):

        self.users = users
        self.timeout = timeout
        self.clock = clock

        self._sessions = {}
        self._lock = Lock()

        self._confirmation = CardConfirmationService(
            users=users,
            timeout=60,
            clock=clock
        )

    def _station_busy(self, station_id):

        session = self._sessions.get(station_id)

        if session is None:
            return False

        if self.clock() >= session.expires_at:
            self._sessions.pop(station_id, None)
            return False

        return True

    def start_confirmation(self, station_id, uid):

        with self._lock:

            # Aktif oturum varken yeni islem baslatilamaz.
            if self._station_busy(station_id):
                return "STATION_BUSY", None

            return self._confirmation.start_confirmation(
                station_id,
                uid
            )

    def confirm_and_create_session(
        self,
        station_id,
        confirmation_id,
        authenticated_user_id
    ):

        with self._lock:

            if self._station_busy(station_id):
                return "STATION_BUSY", None

            pending = self._confirmation.pending.get(
                station_id
            )

            result = self._confirmation.confirm(
                station_id,
                confirmation_id,
                authenticated_user_id
            )

            if result != "CARD_CONFIRMED":
                return result, None

            # Onay basariliysa yeni oturum olustur.
            session_id = secrets.token_urlsafe(32)

            session = TransactionSession(
                session_id=session_id,
                user_id=pending.user_id,
                station_id=station_id,
                uid=pending.uid,
                expires_at=self.clock() + self.timeout
            )

            self._sessions[station_id] = session

            return "SESSION_CREATED", session_id

    def _validate_session(
        self,
        station_id,
        session_id,
        authenticated_user_id
    ):

        session = self._sessions.get(station_id)

        if session is None:
            return "SESSION_NOT_FOUND"

        # Oturum suresi kontrolu.
        if self.clock() >= session.expires_at:
            self._sessions.pop(station_id, None)
            return "SESSION_EXPIRED"

        # Oturum token kontrolu.
        if not isinstance(session_id, str):
            return "INVALID_SESSION"

        if not session_id.isascii():
            return "INVALID_SESSION"

        if not secrets.compare_digest(
            session_id,
            session.session_id
        ):
            return "INVALID_SESSION"

        # Kullanici kontrolu.
        if authenticated_user_id != session.user_id:
            return "USER_MISMATCH"

        # Kart ve hesap durumu tekrar kontrol edilir.
        result = check_card(
            session.uid,
            self.users
        )

        if result != "CARD_RECOGNIZED":
            self._sessions.pop(station_id, None)
            return result

        # Kart baska kullaniciya devredilmis olabilir.
        user = self.users[session.uid]

        if user.user_id != session.user_id:
            self._sessions.pop(station_id, None)
            return "CARD_OWNER_CHANGED"

        return "SESSION_VALID"

    def validate_session(
        self,
        station_id,
        session_id,
        authenticated_user_id
    ):

        with self._lock:

            return self._validate_session(
                station_id,
                session_id,
                authenticated_user_id
            )

    def consume_session(
        self,
        station_id,
        session_id,
        authenticated_user_id
    ):

        with self._lock:

            result = self._validate_session(
                station_id,
                session_id,
                authenticated_user_id
            )

            if result != "SESSION_VALID":
                return result

            # Kullanilan oturum tekrar kullanilamaz.
            self._sessions.pop(station_id, None)

            return "SESSION_CONSUMED"
