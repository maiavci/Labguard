from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .. import rate_limit
from ..database import get_db
from ..models import LoginEvent, User, UserSession, utcnow
from ..schemas import LoginIn, LoginOut, PasswordChange, UserOut
from ..security import create_session, current_session, current_user, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["giriş"])

# Kayıtlı olmayan e-postada da aynı süre harcansın diye.
_DUMMY_HASH = hash_password("kullanici-yok")


def _record(db: Session, user: User, kind: str) -> None:
    db.add(LoginEvent(lab_id=user.lab_id, type=kind, user_name=user.full_name, email=user.email))


@router.post("/login", response_model=LoginOut)
def login(data: LoginIn, request: Request, db: Session = Depends(get_db)):
    attempt = (data.email, request.client.host if request.client else "")
    if rate_limit.is_blocked(attempt):
        raise HTTPException(429, "Çok fazla hatalı deneme. 15 dakika sonra tekrar deneyin.")
    user = db.scalar(select(User).where(User.email == data.email))
    valid = verify_password(data.password, user.password_hash if user else _DUMMY_HASH)
    if user is None or not valid or not user.active:
        rate_limit.record_failure(attempt)
        raise HTTPException(401, "E-posta veya parola hatalı")
    rate_limit.clear(attempt)
    db.execute(delete(UserSession).where(UserSession.expires_at <= utcnow()))
    _record(db, user, "login")
    return LoginOut(token=create_session(db, user), user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user


@router.post("/logout", status_code=204)
def logout(session: UserSession = Depends(current_session), db: Session = Depends(get_db)):
    _record(db, db.get(User, session.user_id), "logout")
    db.delete(session)
    db.commit()
    return Response(status_code=204)


@router.post("/password", status_code=204)
def change_password(data: PasswordChange, session: UserSession = Depends(current_session),
                    db: Session = Depends(get_db)):
    user = db.get(User, session.user_id)
    attempt = (user.email, "parola")
    if rate_limit.is_blocked(attempt):
        raise HTTPException(429, "Çok fazla hatalı deneme. 15 dakika sonra tekrar deneyin.")
    if not verify_password(data.current_password, user.password_hash):
        rate_limit.record_failure(attempt)
        raise HTTPException(403, "Mevcut parola hatalı")
    rate_limit.clear(attempt)
    user.password_hash = hash_password(data.new_password)
    # Bu oturum açık kalır, diğerleri kapanır.
    db.execute(delete(UserSession).where(UserSession.user_id == user.id,
                                         UserSession.token_hash != session.token_hash))
    db.commit()
    return Response(status_code=204)
