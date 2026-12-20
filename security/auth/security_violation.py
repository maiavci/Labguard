
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from threading import Lock
from typing import Optional


# Guvenlik incelemesine alinabilecek olaylar.
REVIEWABLE_EVENTS = frozenset({
    "WEIGHT_MISMATCH",
    "WRONG_WEIGHT_DIRECTION",
    "UNAUTHORIZED_REMOVAL",
    "UNAUTHORIZED_RETURN",
    "CABINET_TAMPERING"
})

# Dogrudan kullanici ihlali sayilmayacak olaylar.
INFORMATIONAL_EVENTS = frozenset({
    "UNKNOWN_CARD",
    "INVALID_UID",
    "ACCESS_DENIED",
    "SESSION_EXPIRED",
    "ACCOUNT_FROZEN",
    "INVALID_WEIGHT_READING",
    "UNSTABLE_WEIGHT",
    "NO_WEIGHT_CHANGE"
})


@dataclass(frozen=True)
class SecurityEvent:

    event_id: str
    station_id: str
    event_type: str
    user_id: Optional[int]
    created_at: datetime
    status: str

    reviewed_by: Optional[int] = None
    reviewed_at: Optional[datetime] = None
    evidence: Optional[str] = None


class SecurityViolationService:

    def __init__(
        self,
        users,
        admin_ids,
        clock=None
    ):

        self.users = users
        self.admin_ids = frozenset(admin_ids)

        self.clock = clock or (
            lambda: datetime.now(timezone.utc)
        )

        self.violation_limit = 3
        self.freeze_days = 10

        self._events = {}
        self._counts = {}
        self._lock = Lock()

    def _find_user(self, user_id):

        for user in self.users.values():

            if user.user_id == user_id:
                return user

        return None

    def record_event(
        self,
        event_id,
        station_id,
        event_type,
        user_id=None
    ):

        with self._lock:

            if not isinstance(event_id, str) or not event_id.strip():
                return "INVALID_EVENT_ID"

            if not isinstance(station_id, str) or not station_id.strip():
                return "INVALID_STATION"

            if not isinstance(event_type, str):
                return "UNKNOWN_EVENT_TYPE"

            if user_id is not None:

                if type(user_id) is not int:
                    return "INVALID_USER"

                if self._find_user(user_id) is None:
                    return "UNKNOWN_USER"

            if event_id in self._events:

                old = self._events[event_id]

                if (
                    old.station_id == station_id
                    and old.event_type == event_type
                    and old.user_id == user_id
                ):
                    return "DUPLICATE_EVENT"

                return "EVENT_ID_CONFLICT"

            if event_type in REVIEWABLE_EVENTS:

                status = "PENDING_REVIEW"

            elif event_type in INFORMATIONAL_EVENTS:

                status = "INFORMATIONAL"

            else:

                return "UNKNOWN_EVENT_TYPE"

            event = SecurityEvent(
                event_id=event_id,
                station_id=station_id,
                event_type=event_type,
                user_id=user_id,
                created_at=self.clock(),
                status=status
            )

            self._events[event_id] = event

            return status

    def confirm_violation(
        self,
        event_id,
        authenticated_admin_id,
        evidence
    ):

        with self._lock:

            # Sadece yetkili yonetici onay verebilir.
            if (
                type(authenticated_admin_id) is not int
                or authenticated_admin_id not in self.admin_ids
            ):
                return "ADMIN_REQUIRED"

            event = self._events.get(event_id)

            if event is None:
                return "EVENT_NOT_FOUND"

            if event.status == "CONFIRMED":
                return "ALREADY_CONFIRMED"

            if event.status != "PENDING_REVIEW":
                return "NOT_REVIEWABLE"

            if event.user_id is None:
                return "UNATTRIBUTED_EVENT"

            if event.user_id == authenticated_admin_id:
                return "SELF_REVIEW_DENIED"

            if not isinstance(evidence, str) or not evidence.strip():
                return "EVIDENCE_REQUIRED"

            user = self._find_user(event.user_id)

            if user is None:
                return "UNKNOWN_USER"

            now = self.clock()

            # Yonetici onayi ve inceleme kaydi.
            self._events[event_id] = replace(
                event,
                status="CONFIRMED",
                reviewed_by=authenticated_admin_id,
                reviewed_at=now,
                evidence=evidence.strip()
            )

            # Aktif dondurma suresini uzatma.
            if (
                user.frozen_until is not None
                and now < user.frozen_until
            ):
                return "ACCOUNT_ALREADY_FROZEN"

            count = self._counts.get(user.user_id, 0) + 1

            self._counts[user.user_id] = count

            # Ucuncu dogrulanmis ihlal.
            if count >= self.violation_limit:

                user.frozen_until = now + timedelta(
                    days=self.freeze_days
                )

                self._counts[user.user_id] = 0

                return "ACCOUNT_FROZEN"

            return "VIOLATION_RECORDED"

    def violation_count(self, user_id):

        with self._lock:
            return self._counts.get(user_id, 0)

    def get_event(self, event_id):

        with self._lock:
            return self._events.get(event_id)
