from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Equipment, Loan, Notification, User, utcnow
from ..notifications import create_due_reminders
from ..schemas import NotificationOut
from ..security import current_user

router = APIRouter(prefix="/api/notifications", tags=["bildirimler"])

MESSAGES = {
    "borrowed": "{name} ödünç alındı. İade süresi 15 gün.",
    "due_reminder": "{name} için iade süresi doluyor, lütfen iade edin.",
    "thanks": "{name} zamanında iade edildi, teşekkürler.",
}


@router.get("", response_model=list[NotificationOut])
def my_notifications(user: User = Depends(current_user), db: Session = Depends(get_db)):
    create_due_reminders(db, user.id)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()  # aynı anda gelen başka istek hatırlatmayı eklemiş
    rows = db.execute(
        select(Notification, Equipment.name, Loan.due_at)
        .join(Loan, Loan.id == Notification.loan_id)
        .join(Equipment, Equipment.id == Loan.equipment_id)
        .where(Notification.user_id == user.id)
        .order_by(Notification.id.desc())
        .limit(50)
    )
    return [
        NotificationOut(id=n.id, type=n.type, message=MESSAGES[n.type].format(name=name),
                        due_at=due_at, created_at=n.created_at, read=n.read_at is not None)
        for n, name, due_at in rows
    ]


@router.post("/{notification_id}/read", status_code=204)
def mark_read(notification_id: int, user: User = Depends(current_user),
              db: Session = Depends(get_db)):
    notification = db.scalar(select(Notification).where(
        Notification.id == notification_id, Notification.user_id == user.id))
    if notification is None:
        raise HTTPException(404, "Bildirim bulunamadı")
    notification.read_at = notification.read_at or utcnow()
    db.commit()
