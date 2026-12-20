"""Kullanıcının ödünç/iade işlemleri ve yöneticinin doğrulama uyarıları."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..loans import alert_out, apply_stock, confirm_operation, expire_stale, latest_reading
from ..models import Equipment, Operation, User, VerificationAlert, utcnow
from ..schemas import AlertOut, AlertResolve, OperationOut
from ..security import current_user, require_admin

router = APIRouter(prefix="/api", tags=["ödünç/iade"])


def _out(db: Session, op: Operation) -> OperationOut:
    return OperationOut(id=op.id, kind=op.kind, status=op.status,
                        equipment_name=db.get(Equipment, op.equipment_id).name,
                        created_at=op.created_at)


def _own(db: Session, operation_id: int, user: User) -> Operation:
    expire_stale(db, user.lab_id)
    op = db.scalar(select(Operation).where(Operation.id == operation_id,
                                           Operation.user_id == user.id))
    if op is None:
        raise HTTPException(404, "İşlem bulunamadı")
    return op


@router.get("/operations", response_model=list[OperationOut])
def my_operations(user: User = Depends(current_user), db: Session = Depends(get_db)):
    expire_stale(db, user.lab_id)
    db.commit()
    ops = db.scalars(select(Operation).where(Operation.user_id == user.id)
                     .order_by(Operation.id.desc()).limit(20))
    return [_out(db, op) for op in ops]


@router.post("/operations/{operation_id}/confirm", response_model=OperationOut)
def confirm(operation_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    op = _own(db, operation_id, user)
    confirm_operation(db, op)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Dolapta başka bir işlem sürüyor")
    return _out(db, op)


@router.post("/operations/{operation_id}/cancel", response_model=OperationOut)
def cancel(operation_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    op = _own(db, operation_id, user)
    reading = latest_reading(db, user.lab_id)
    if op.status not in ("awaiting_confirm", "awaiting_door"):
        raise HTTPException(409, "İşlem zaten sonuçlanmış")
    if op.status == "awaiting_door" and reading.door_open:
        raise HTTPException(409, "Kapak açıkken işlem iptal edilemez")
    op.status, op.finished_at = "cancelled", utcnow()
    db.commit()
    return _out(db, op)


@router.get("/admin/alerts", response_model=list[AlertOut])
def alerts(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(VerificationAlert).where(VerificationAlert.lab_id == admin.lab_id)
                      .order_by(VerificationAlert.id.desc()).limit(100))
    return [alert_out(db, alert) for alert in rows]


@router.post("/admin/alerts/{alert_id}/resolve", response_model=AlertOut)
def resolve(alert_id: int, data: AlertResolve, admin: User = Depends(require_admin),
            db: Session = Depends(get_db)):
    alert = db.scalar(select(VerificationAlert).where(
        VerificationAlert.id == alert_id, VerificationAlert.lab_id == admin.lab_id))
    if alert is None:
        raise HTTPException(404, "Uyarı bulunamadı")
    if alert.resolved_at is not None:
        raise HTTPException(409, "Uyarı zaten kapatılmış")
    if data.apply_stock:
        if alert.operation_id is None:
            raise HTTPException(409, "Kayıt dışı değişiklikte güncellenecek işlem yok")
        alert.loan_id = apply_stock(db, db.get(Operation, alert.operation_id)).id
    alert.resolved_at, alert.resolved_by = utcnow(), admin.id
    db.commit()
    return alert_out(db, alert)
