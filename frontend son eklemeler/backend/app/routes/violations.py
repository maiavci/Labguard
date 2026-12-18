"""İhlaller ve hesap dondurma. İhlali yönetici kaydeder; kayıt "doğrulanmış" sayılır."""

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import AccountFreeze, Loan, User, Violation, utcnow
from ..schemas import AccountOut, FreezeLift, FreezeOut, ViolationCreate, ViolationOut
from ..security import current_user, require_admin

router = APIRouter(prefix="/api", tags=["ihlal ve dondurma"])

VIOLATIONS_PER_FREEZE = 3
FREEZE_DAYS = 10


def _freeze_if_due(db: Session, violation: Violation) -> None:
    """Her üçüncü ihlalde (3, 6, 9...) 10 gün dondurur."""
    count = db.scalar(select(func.count()).where(Violation.user_id == violation.user_id))
    if count % VIOLATIONS_PER_FREEZE:
        return
    # Süren bir dondurma varsa yenisi onun bitiminden başlar.
    current_end = db.scalar(select(func.max(AccountFreeze.ends_at)).where(
        AccountFreeze.user_id == violation.user_id, AccountFreeze.lifted_at.is_(None)))
    start = max(utcnow(), current_end or utcnow())
    db.add(AccountFreeze(lab_id=violation.lab_id, user_id=violation.user_id,
                         starts_at=start, ends_at=start + timedelta(days=FREEZE_DAYS)))


@router.post("/admin/violations", response_model=ViolationOut, status_code=201)
def create_violation(data: ViolationCreate, admin: User = Depends(require_admin),
                     db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.id == data.user_id, User.lab_id == admin.lab_id))
    if user is None:
        raise HTTPException(404, "Kullanıcı bulunamadı")
    if data.loan_id is not None:
        loan = db.scalar(select(Loan).where(Loan.id == data.loan_id, Loan.user_id == user.id))
        if loan is None:
            raise HTTPException(404, "Bu kullanıcıya ait böyle bir ödünç yok")
        # Çift tıklama ya da iki yönetici aynı olayı iki kez saymasın.
        if db.scalar(select(Violation.id).where(Violation.loan_id == loan.id)):
            raise HTTPException(409, "Bu ödünç için zaten ihlal kaydı var")

    violation = Violation(lab_id=admin.lab_id, verified_by=admin.id, **data.model_dump())
    db.add(violation)
    db.flush()
    _freeze_if_due(db, violation)
    db.commit()
    return violation


@router.get("/admin/violations", response_model=list[ViolationOut])
def violations(user_id: int | None = None, admin: User = Depends(require_admin),
               db: Session = Depends(get_db)):
    query = select(Violation).where(Violation.lab_id == admin.lab_id)
    if user_id is not None:
        query = query.where(Violation.user_id == user_id)
    return db.scalars(query.order_by(Violation.id.desc()).limit(200)).all()


@router.get("/admin/freezes", response_model=list[FreezeOut])
def freezes(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return db.scalars(select(AccountFreeze).where(AccountFreeze.lab_id == admin.lab_id)
                      .order_by(AccountFreeze.id.desc()).limit(200)).all()


@router.post("/admin/freezes/{freeze_id}/lift", response_model=FreezeOut)
def lift(freeze_id: int, data: FreezeLift, admin: User = Depends(require_admin),
         db: Session = Depends(get_db)):
    freeze = db.scalar(select(AccountFreeze).where(
        AccountFreeze.id == freeze_id, AccountFreeze.lab_id == admin.lab_id))
    if freeze is None:
        raise HTTPException(404, "Dondurma bulunamadı")
    if freeze.user_id == admin.id:
        raise HTTPException(403, "Kendi dondurmanızı açamazsınız")
    if freeze.lifted_at is not None or freeze.ends_at <= utcnow():
        raise HTTPException(409, "Dondurma zaten sona ermiş")
    freeze.lifted_at, freeze.lifted_by, freeze.lift_reason = utcnow(), admin.id, data.reason
    db.commit()
    return freeze


@router.get("/account", response_model=AccountOut)
def my_account(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Kullanıcının kendi ihlal sayısı ve varsa dondurmanın bitiş zamanı."""
    now = utcnow()
    # Art arda dondurmalarda en son bitiş tarihi gösterilir.
    frozen_until = db.scalar(select(func.max(AccountFreeze.ends_at)).where(
        AccountFreeze.user_id == user.id, AccountFreeze.lifted_at.is_(None),
        AccountFreeze.ends_at > now))
    count = db.scalar(select(func.count()).where(Violation.user_id == user.id))
    return AccountOut(violation_count=count, frozen_until=frozen_until)
