"""Uygulama içi bildirimler. İşlevler commit etmez; çağıran eder."""

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Loan, Notification, utcnow


def notify(db: Session, loan: Loan, kind: str) -> None:
    db.add(Notification(lab_id=loan.lab_id, user_id=loan.user_id, loan_id=loan.id, type=kind))


def create_due_reminders(db: Session, user_id: int) -> None:
    """15. günde (son gün) ve sonrasında, iade edilmemiş ödünçler için bir kez hatırlatır.

    Zamanlanmış görev yerine kullanıcı bildirimlerini istediğinde üretilir.
    """
    reminded = select(Notification.loan_id).where(Notification.type == "due_reminder")
    for loan in db.scalars(select(Loan).where(
            Loan.user_id == user_id, Loan.returned_at.is_(None),
            Loan.due_at <= utcnow() + timedelta(days=1), Loan.id.not_in(reminded))):
        notify(db, loan, "due_reminder")
