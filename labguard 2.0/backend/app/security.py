import hashlib
import hmac
import secrets
from datetime import timedelta

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import get_db
from .models import User, UserSession, utcnow

SESSION_HOURS = 12
_bearer = HTTPBearer(auto_error=False)


def hash_key(key: str) -> str:
    """Rastgele üretilen anahtarlar (cihaz, oturum) için. Parola için kullanılmaz."""
    return hashlib.sha256(key.encode()).hexdigest()


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}:{_scrypt(password, salt).hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt, digest = stored.split(":")
    return hmac.compare_digest(_scrypt(password, bytes.fromhex(salt)), bytes.fromhex(digest))


def create_session(db: Session, user: User) -> str:
    token = secrets.token_urlsafe(32)
    db.add(UserSession(
        token_hash=hash_key(token),
        lab_id=user.lab_id,
        user_id=user.id,
        expires_at=utcnow() + timedelta(hours=SESSION_HOURS),
    ))
    db.commit()
    return token


def current_session(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> UserSession:
    session = None
    if credentials:
        session = db.scalar(select(UserSession).where(
            UserSession.token_hash == hash_key(credentials.credentials),
            UserSession.expires_at > utcnow(),
        ))
    if session is None:
        raise HTTPException(401, "Oturum gerekli", headers={"WWW-Authenticate": "Bearer"})
    return session


def current_user(
    session: UserSession = Depends(current_session),
    db: Session = Depends(get_db),
) -> User:
    return db.get(User, session.user_id)


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Yönetici yetkisi gerekli")
    return user
