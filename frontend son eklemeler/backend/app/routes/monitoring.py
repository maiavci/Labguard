"""Okuma uçları ve canlı akış. Her sorgu kullanıcının laboratuvarıyla sınırlıdır."""

import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from ..database import SessionLocal, get_db
from ..loans import alert_out, lost_equipment_ids
from ..models import (Equipment, Event, Loan, LoanClosure, SensorReading, User, UserSession,
                      VerificationAlert, utcnow)
from ..schemas import AlertOut, EquipmentStatus, EventOut, LoanOut, ReadingOut
from ..security import current_session, current_user, require_admin

router = APIRouter(prefix="/api", tags=["izleme"])

POLL_SECONDS = 1
Limit = Query(default=100, ge=1, le=500)


def _latest(db: Session, model, lab_id: int, limit: int):
    return db.scalars(
        select(model).where(model.lab_id == lab_id).order_by(model.id.desc()).limit(limit)).all()


@router.get("/status", response_model=ReadingOut | None)
def status(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Son ölçüm; henüz ölçüm gelmediyse null."""
    rows = _latest(db, SensorReading, user.lab_id, 1)
    return rows[0] if rows else None


@router.get("/readings", response_model=list[ReadingOut])
def readings(limit: int = Limit, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _latest(db, SensorReading, user.lab_id, limit)


@router.get("/events", response_model=list[EventOut])
def events(limit: int = Limit, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return _latest(db, Event, admin.lab_id, limit)


@router.get("/equipment", response_model=list[EquipmentStatus])
def search_equipment(q: str = "", user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.execute(
        select(Equipment, Loan.id)
        .outerjoin(Loan, and_(Loan.equipment_id == Equipment.id, Loan.returned_at.is_(None)))
        .where(Equipment.lab_id == user.lab_id)
        .order_by(Equipment.name)
    ).all()
    # Süzme Python'da: SQLite'ın lower() işlevi Türkçe harfleri dönüştürmez.
    needle = _fold(q)
    lost = lost_equipment_ids(db, user.lab_id)
    return [
        EquipmentStatus(id=item.id, name=item.name, location=item.location, weight_g=item.weight_g,
                        available=loan_id is None and item.id not in lost, lost=item.id in lost)
        for item, loan_id in rows if needle in _fold(item.name)
    ]


def _fold(text: str) -> str:
    return text.replace("İ", "i").replace("I", "ı").casefold()


@router.get("/loans", response_model=list[LoanOut])
def loans(limit: int = Limit, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Stok geçmişi. Yönetici laboratuvarın tümünü, kullanıcı yalnızca kendisininkini görür."""
    query = (
        select(Loan, Equipment.name, User.full_name, LoanClosure.lost)
        .join(Equipment, Equipment.id == Loan.equipment_id)
        .join(User, User.id == Loan.user_id)
        .outerjoin(LoanClosure, LoanClosure.loan_id == Loan.id)
        .where(Loan.lab_id == user.lab_id)
        .order_by(Loan.id.desc())
        .limit(limit)
    )
    if user.role != "admin":
        query = query.where(Loan.user_id == user.id)
    return [
        LoanOut(id=loan.id, user_id=loan.user_id, equipment_name=equipment_name,
                user_name=user_name, taken_at=loan.taken_at, due_at=loan.due_at,
                returned_at=loan.returned_at, lost=bool(lost))
        for loan, equipment_name, user_name, lost in db.execute(query)
    ]


def collect_updates(token_hash: str, cursor: dict) -> list[tuple[str, str]] | None:
    """cursor'dan sonraki kayıtlar. Oturum kapandıysa None döner."""
    with SessionLocal() as db:
        session = db.scalar(select(UserSession).where(
            UserSession.token_hash == token_hash, UserSession.expires_at > utcnow()))
        if session is None:
            return None
        user = db.get(User, session.user_id)
        sources = [("reading", SensorReading, ReadingOut)]
        if user.role == "admin":
            sources.append(("event", Event, EventOut))
            sources.append(("alert", VerificationAlert, AlertOut))

        updates = []
        for name, model, schema in sources:
            if name not in cursor:
                # Akış açıldığında eski kayıtlar tekrar gönderilmez.
                cursor[name] = db.scalar(
                    select(func.max(model.id)).where(model.lab_id == user.lab_id)) or 0
                continue
            rows = db.scalars(select(model)
                              .where(model.lab_id == user.lab_id, model.id > cursor[name])
                              .order_by(model.id).limit(100))
            for row in rows:
                cursor[name] = row.id
                out = alert_out(db, row) if name == "alert" else schema.model_validate(row)
                updates.append((name, json.dumps(out.model_dump(mode="json"))))
        return updates


@router.get("/live")
async def live(session: UserSession = Depends(current_session)):
    """Server-Sent Events: yeni ölçüm (`reading`), yöneticiye `event` ve `alert`."""
    token_hash = session.token_hash

    async def stream():
        cursor: dict = {}
        yield ": baglandi\n\n"
        while True:
            updates = await run_in_threadpool(collect_updates, token_hash, cursor)
            if updates is None:
                return
            for name, data in updates:
                yield f"event: {name}\ndata: {data}\n\n"
            if not updates:
                yield ": ayakta\n\n"
            await asyncio.sleep(POLL_SECONDS)

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache"})
