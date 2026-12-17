"""Yönetici işlemleri. Her sorgu yöneticinin kendi laboratuvarıyla sınırlıdır."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Equipment, Loan, Operation, User, UserSession, utcnow
from ..schemas import (EquipmentCreate, EquipmentOut, EquipmentUpdate, UserCreate, UserOut,
                       UserUpdate, PasswordReset)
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
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    return _save(db, user, USER_CONFLICT)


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
