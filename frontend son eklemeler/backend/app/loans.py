"""Ödünç/iade akışı.

1. ESP32 kart ve etiketi gönderir      -> işlem: awaiting_confirm
2. Kullanıcı kendi hesabından onaylar  -> awaiting_door (o anki ağırlık saklanır)
3. Kapak açılıp kapanınca ağırlık farkı ekipmanla karşılaştırılır
   -> completed (stok güncellenir) ya da mismatch (stok değişmez, uyarı açılır)
Onaylı işlem yokken ağırlık değişirse kayıt dışı değişiklik uyarısı açılır.

Buradaki işlevler commit etmez; çağıran eder.
"""

from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import (AccountFreeze, Equipment, Loan, LoanClosure, Operation, SensorReading, User,
                     VerificationAlert, utcnow)
from .notifications import notify
from .schemas import AlertOut

MAX_TOLERANCE_G = 20
TOLERANCE_RATIO = 0.10
OPERATION_TIMEOUT = timedelta(minutes=5)
READING_MAX_AGE = timedelta(seconds=60)
OPEN_STATUSES = ("awaiting_confirm", "awaiting_door")


def latest_reading(db: Session, lab_id: int) -> SensorReading | None:
    return db.scalar(select(SensorReading).where(SensorReading.lab_id == lab_id)
                     .order_by(SensorReading.id.desc()).limit(1))


def alert_out(db: Session, alert: VerificationAlert) -> AlertOut:
    out = AlertOut.model_validate(alert)
    source = None
    if alert.operation_id is not None:
        source = db.get(Operation, alert.operation_id)
    elif alert.loan_id is not None:
        source = db.get(Loan, alert.loan_id)
    if source is not None:
        out.user_name = db.get(User, source.user_id).full_name
        out.equipment_name = db.get(Equipment, source.equipment_id).name
    return out


def open_loan(db: Session, equipment_id: int) -> Loan | None:
    return db.scalar(select(Loan).where(Loan.equipment_id == equipment_id,
                                        Loan.returned_at.is_(None)))


def tolerance_g(weight_g: float) -> float:
    # Sabit tolerans, ondan hafif ekipmanı hiç alınmadan "alındı" sayardı.
    return min(weight_g * TOLERANCE_RATIO, MAX_TOLERANCE_G)


def lost_equipment_ids(db: Session, lab_id: int) -> set[int]:
    return set(db.scalars(
        select(Loan.equipment_id).join(LoanClosure, LoanClosure.loan_id == Loan.id)
        .where(Loan.lab_id == lab_id, LoanClosure.lost.is_(True), LoanClosure.found_at.is_(None))))


def expire_stale(db: Session, lab_id: int) -> None:
    now = utcnow()
    reading = latest_reading(db, lab_id)
    # Kapak açıkken onaylanmış işlem düşürülmez: kullanıcı dolabın başındadır.
    door_in_use = (reading is not None and reading.door_open
                   and now - reading.recorded_at < OPERATION_TIMEOUT)
    for op in db.scalars(select(Operation).where(Operation.lab_id == lab_id,
                                                 Operation.status.in_(OPEN_STATUSES))):
        since = op.confirmed_at or op.created_at
        if now - since > OPERATION_TIMEOUT and not (op.status == "awaiting_door" and door_in_use):
            op.status, op.finished_at = "expired", now
    db.flush()


def _is_frozen(db: Session, user_id: int) -> bool:
    now = utcnow()
    return db.scalar(select(AccountFreeze.id).where(
        AccountFreeze.user_id == user_id, AccountFreeze.lifted_at.is_(None),
        AccountFreeze.starts_at <= now, AccountFreeze.ends_at > now).limit(1)) is not None


def start_operation(db: Session, lab_id: int, card_uid: str, rfid_tag: str) -> Operation:
    expire_stale(db, lab_id)
    user = db.scalar(select(User).where(User.lab_id == lab_id, User.card_uid == card_uid))
    if user is None:
        raise HTTPException(404, "Kart tanınmıyor")
    if not user.active:
        raise HTTPException(403, "Hesap kapalı")
    item = db.scalar(select(Equipment).where(Equipment.lab_id == lab_id,
                                             Equipment.rfid_tag == rfid_tag))
    if item is None:
        raise HTTPException(404, "Ekipman etiketi tanınmıyor")

    if item.id in lost_equipment_ids(db, lab_id):
        raise HTTPException(409, "Ekipman kayıp olarak işaretli")

    loan = open_loan(db, item.id)
    if loan is not None and loan.user_id != user.id:
        raise HTTPException(409, "Ekipman başka bir kullanıcıda görünüyor")
    kind = "borrow" if loan is None else "return"
    # Dondurulmuş hesap yeni ekipman alamaz ama elindekini iade edebilir.
    if kind == "borrow" and _is_frozen(db, user.id):
        raise HTTPException(403, "Hesap dondurulmuş")

    for op in db.scalars(select(Operation).where(
            Operation.lab_id == lab_id, Operation.status.in_(OPEN_STATUSES),
            (Operation.user_id == user.id) | (Operation.equipment_id == item.id))):
        if op.status == "awaiting_door":
            raise HTTPException(409, "Onaylanmış bir işlem kapağın kapanmasını bekliyor")
        op.status, op.finished_at = "cancelled", utcnow()

    op = Operation(lab_id=lab_id, user_id=user.id, equipment_id=item.id, kind=kind)
    db.add(op)
    db.flush()
    return op


def confirm_operation(db: Session, op: Operation) -> None:
    if op.status != "awaiting_confirm":
        raise HTTPException(409, "Bu işlem onay beklemiyor")
    if op.kind == "borrow" and _is_frozen(db, op.user_id):
        raise HTTPException(403, "Hesap dondurulmuş")
    reading = latest_reading(db, op.lab_id)
    if reading is None or utcnow() - reading.recorded_at > READING_MAX_AGE:
        raise HTTPException(409, "Dolaptan güncel ölçüm alınamıyor")
    if reading.door_open:
        raise HTTPException(409, "Onaylamadan önce kapağı kapatın")
    op.status, op.confirmed_at, op.weight_before_g = "awaiting_door", utcnow(), reading.weight_g


def apply_stock(db: Session, op: Operation) -> Loan:
    loan = open_loan(db, op.equipment_id)
    # Yönetici sonradan onaylasa da dolaptaki hareketin zamanı esas alınır.
    happened_at = op.finished_at or utcnow()
    if op.kind == "borrow":
        if loan is not None:
            raise HTTPException(409, "Ekipman zaten ödünçte")
        if op.equipment_id in lost_equipment_ids(db, op.lab_id):
            raise HTTPException(409, "Ekipman kayıp olarak işaretli")
        loan = Loan(lab_id=op.lab_id, user_id=op.user_id, equipment_id=op.equipment_id,
                    taken_at=happened_at)
        db.add(loan)
        db.flush()
        notify(db, loan, "borrowed")
    else:
        if loan is None or loan.user_id != op.user_id:
            raise HTTPException(409, "İade edilecek açık ödünç yok")
        loan.returned_at = happened_at
        if happened_at <= loan.due_at:
            notify(db, loan, "thanks")
    db.flush()
    return loan


def weight_when_last_closed(db: Session, lab_id: int) -> float | None:
    return db.scalar(select(SensorReading.weight_g)
                     .where(SensorReading.lab_id == lab_id, SensorReading.door_open.is_(False))
                     .order_by(SensorReading.id.desc()).limit(1))


def door_closed(db: Session, lab_id: int, weight_g: float, baseline_g: float | None) -> None:
    """Kapak kapandığında ağırlık değişimini denetler.

    baseline_g: kapak açılmadan önceki son ağırlık.
    """
    op = db.scalar(select(Operation).where(Operation.lab_id == lab_id,
                                           Operation.status == "awaiting_door"))
    if op is None:
        if baseline_g is not None and abs(weight_g - baseline_g) > MAX_TOLERANCE_G:
            db.add(VerificationAlert(lab_id=lab_id, expected_change_g=0,
                                     measured_change_g=weight_g - baseline_g))
        return
    item = db.get(Equipment, op.equipment_id)
    expected = -item.weight_g if op.kind == "borrow" else item.weight_g
    measured = weight_g - op.weight_before_g
    op.finished_at = utcnow()

    if abs(measured - expected) <= tolerance_g(item.weight_g):
        apply_stock(db, op)
        op.status = "completed"
        return

    op.status = "mismatch"
    loan = open_loan(db, op.equipment_id)
    db.add(VerificationAlert(lab_id=lab_id, operation_id=op.id, loan_id=loan.id if loan else None,
                             expected_change_g=expected, measured_change_g=measured))
