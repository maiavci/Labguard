"""Yönetici işlemleri. Her sorgu yöneticinin kendi laboratuvarıyla sınırlıdır."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..loans import OPEN_STATUSES, expire_stale
from ..models import (Equipment, Loan, LoanClosure, LoginEvent, Operation, User, UserSession,
                      utcnow)
from ..schemas import (EquipmentCreate, EquipmentOut, EquipmentUpdate, LoanClose, LoginEventOut, UserCreate,
                       UserOut, UserUpdate, PasswordReset)
from ..security import hash_password, require_admin

router = APIRouter(prefix="/api/admin", tags=["yönetici"])


def _save(db: Session, record, conflict: str):
    db.add(record)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, conflict)
    return record


def _find(db: Session, model, record_id: int, lab_id: int):
    record = db.scalar(select(model).where(model.id == record_id, model.lab_id == lab_id))
    if record is None:
        # Başka laboratuvarın kaydı da "yok" sayılır.
        raise HTTPException(404, "Kayıt bulunamadı")
    return record


USER_CONFLICT = "Bu e-posta ya da kart zaten kayıtlı"
EQUIPMENT_CONFLICT = "Bu RFID etiketi zaten kayıtlı"


@router.get("/users", response_model=list[UserOut])
def list_users(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return db.scalars(select(User).where(User.lab_id == admin.lab_id).order_by(User.full_name)).all()


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(data: UserCreate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = User(lab_id=admin.lab_id, password_hash=hash_password(data.password),
                **data.model_dump(exclude={"password"}))
    return _save(db, user, USER_CONFLICT)


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(user_id: int, data: UserUpdate, admin: User = Depends(require_admin),
                db: Session = Depends(get_db)):
    user = _find(db, User, user_id, admin.lab_id)
    if user.id == admin.id and data.role not in (None, user.role):
        raise HTTPException(403, "Kendi yetkinizi değiştiremezsiniz")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    return _save(db, user, USER_CONFLICT)


@router.delete("/users/{user_id}", status_code=204)
def delete_user(user_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = _find(db, User, user_id, admin.lab_id)
    if user.id == admin.id:
        raise HTTPException(403, "Kendi hesabınızı silemezsiniz")
    if db.scalar(select(Loan.id).where(Loan.user_id == user.id, Loan.returned_at.is_(None)).limit(1)):
        raise HTTPException(409, "Kullanıcının iade etmediği ekipman var")
    try:
        db.execute(delete(UserSession).where(UserSession.user_id == user.id))
        db.delete(user)
        db.commit()
    except IntegrityError:
        # Ödünç, işlem, ihlal gibi kayıtlar kullanıcıya bağlıdır; geçmiş silinmez.
        db.rollback()
        raise HTTPException(409, "Kullanıcının geçmiş kayıtları var, silinemez. "
                                 "Bunun yerine hesabı kapatabilirsiniz.")


@router.get("/logins", response_model=list[LoginEventOut])
def list_logins(limit: int = Query(default=100, ge=1, le=500),
                admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return db.scalars(select(LoginEvent).where(LoginEvent.lab_id == admin.lab_id)
                      .order_by(LoginEvent.id.desc()).limit(limit)).all()


@router.post("/users/{user_id}/password", status_code=204)
def reset_password(user_id: int, data: PasswordReset, admin: User = Depends(require_admin),
                   db: Session = Depends(get_db)):
    user = _find(db, User, user_id, admin.lab_id)
    user.password_hash = hash_password(data.password)
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    db.commit()


@router.post("/users/{user_id}/deactivate", response_model=UserOut)
def deactivate_user(user_id: int, admin: User = Depends(require_admin),
                    db: Session = Depends(get_db)):
    user = _find(db, User, user_id, admin.lab_id)
    if user.id == admin.id:
        raise HTTPException(403, "Kendi hesabınızı kapatamazsınız")
    # Kapalı hesap giriş yapamadığı için elindekini iade de onaylayamaz.
    if db.scalar(select(Loan.id).where(Loan.user_id == user.id, Loan.returned_at.is_(None)).limit(1)):
        raise HTTPException(409, "Kullanıcının iade etmediği ekipman var")
    user.active = False
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    for op in db.scalars(select(Operation).where(
            Operation.user_id == user.id,
            Operation.status.in_(("awaiting_confirm", "awaiting_door")))):
        op.status, op.finished_at = "cancelled", utcnow()
    db.commit()
    return user


@router.post("/users/{user_id}/activate", response_model=UserOut)
def activate_user(user_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = _find(db, User, user_id, admin.lab_id)
    user.active = True
    db.commit()
    return user


@router.get("/equipment", response_model=list[EquipmentOut])
def list_equipment(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return db.scalars(
        select(Equipment).where(Equipment.lab_id == admin.lab_id).order_by(Equipment.name)).all()


@router.post("/equipment", response_model=EquipmentOut, status_code=201)
def create_equipment(data: EquipmentCreate, admin: User = Depends(require_admin),
                     db: Session = Depends(get_db)):
    return _save(db, Equipment(lab_id=admin.lab_id, **data.model_dump()), EQUIPMENT_CONFLICT)


@router.patch("/equipment/{equipment_id}", response_model=EquipmentOut)
def update_equipment(equipment_id: int, data: EquipmentUpdate, admin: User = Depends(require_admin),
                     db: Session = Depends(get_db)):
    item = _find(db, Equipment, equipment_id, admin.lab_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(item, field, value)
    return _save(db, item, EQUIPMENT_CONFLICT)


@router.post("/loans/{loan_id}/close", status_code=204)
def close_loan(loan_id: int, data: LoanClose, admin: User = Depends(require_admin),
               db: Session = Depends(get_db)):
    """Cihaz olmadan ödüncü kapatır: elden iade (lost=false) ya da kayıp (lost=true)."""
    loan = _find(db, Loan, loan_id, admin.lab_id)
    if loan.returned_at is not None:
        raise HTTPException(409, "Bu ödünç zaten kapanmış")
    expire_stale(db, admin.lab_id)
    for op in db.scalars(select(Operation).where(Operation.equipment_id == loan.equipment_id,
                                                 Operation.status.in_(OPEN_STATUSES))):
        if op.status == "awaiting_door":
            raise HTTPException(409, "Bu ekipman için dolapta süren bir işlem var")
        op.status, op.finished_at = "cancelled", utcnow()
    loan.returned_at = utcnow()
    db.add(LoanClosure(loan_id=loan.id, lab_id=admin.lab_id, closed_by=admin.id,
                       **data.model_dump()))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Bu ödünç zaten kapanmış")


@router.post("/equipment/{equipment_id}/found", status_code=204)
def mark_found(equipment_id: int, admin: User = Depends(require_admin),
               db: Session = Depends(get_db)):
    item = _find(db, Equipment, equipment_id, admin.lab_id)
    closures = db.scalars(
        select(LoanClosure).join(Loan, Loan.id == LoanClosure.loan_id)
        .where(Loan.equipment_id == item.id, LoanClosure.lost.is_(True),
               LoanClosure.found_at.is_(None))).all()
    if not closures:
        raise HTTPException(409, "Ekipman kayıp olarak işaretli değil")
    for closure in closures:
        closure.found_at = utcnow()
    db.commit()
