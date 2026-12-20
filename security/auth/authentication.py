
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional


@dataclass
class User:
    user_id: int
    name: str
    active: bool = True
    frozen_until: Optional[datetime] = None


def normalize_uid(uid):
    if not isinstance(uid, str):
        return None

    uid = uid.strip().upper()
    parts = uid.split(":")

    if len(parts) not in (4, 7, 10):
        return None

    for part in parts:
        if not re.fullmatch(r"[0-9A-F]{2}", part):
            return None

    return uid


def check_card(uid, users, now=None):

    uid = normalize_uid(uid)

    if uid is None:
        return "INVALID_UID"

    user = users.get(uid)

    if user is None:
        return "UNKNOWN_CARD"

    if not user.active:
        return "ACCOUNT_DISABLED"

    if now is None:
        now = datetime.now(timezone.utc)

    if user.frozen_until is not None:
        if now < user.frozen_until:
            return "ACCOUNT_FROZEN"

    return "CARD_RECOGNIZED"
