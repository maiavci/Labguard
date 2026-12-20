"""ESP32'nin kullandığı uçlar. Kimlik doğrulama X-Device-Key başlığıyla yapılır."""

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field, StrictBool
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..loans import (door_closed, expire_stale, start_operation, start_session,
                     weight_when_last_closed)
from ..models import Event, Lab, SensorReading
from ..schemas import RfidIn, RfidOut
from ..security import hash_key

router = APIRouter(prefix="/api", tags=["cihaz"])

WEIGHT_ALARM_G = 2000


class SensorIn(BaseModel):
    weight_g: float = Field(ge=0, strict=True, allow_inf_nan=False)
    distance_mm: float | None = Field(default=None, strict=True, allow_inf_nan=False)
    door_open: StrictBool
    impact: StrictBool = False
    stable: StrictBool = True


class SensorOut(BaseModel):
    buzzer: bool


def device_lab(
    x_device_key: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> Lab:
    """Laboratuvar, istek gövdesinden değil yalnızca cihaz anahtarından belirlenir."""
    lab = None
    if x_device_key:
        lab = db.scalar(select(Lab).where(Lab.device_key_hash == hash_key(x_device_key)))
    if lab is None:
        raise HTTPException(status_code=401, detail="Geçersiz cihaz anahtarı")
    return lab


@router.post("/sensor", response_model=SensorOut, status_code=201)
def post_sensor(data: SensorIn, lab: Lab = Depends(device_lab), db: Session = Depends(get_db)):
    if not data.stable:
        raise HTTPException(422, "Kararsız ölçüm kabul edilmedi")
    # Yeni ölçüm eklenmeden önce: süresi dolmuş işlem doğrulanmasın.
    expire_stale(db, lab.id)
    previous = db.scalar(
        select(SensorReading)
        .where(SensorReading.lab_id == lab.id)
        .order_by(SensorReading.id.desc())
        .limit(1)
    )
    alarm = data.weight_g >= WEIGHT_ALARM_G

    # Olaylar yalnızca durum değiştiğinde üretilir, her ölçümde değil.
    types = []
    if previous is not None and previous.door_open != data.door_open:
        types.append("door_opened" if data.door_open else "door_closed")
    if alarm and (previous is None or previous.weight_g < WEIGHT_ALARM_G):
        types.append("weight_alarm")
    if data.impact:
        types.append("impact")

    closing = previous is not None and previous.door_open and not data.door_open
    baseline = weight_when_last_closed(db, lab.id) if closing else None

    db.add(SensorReading(lab_id=lab.id, **data.model_dump(exclude={"stable"})))
    db.add_all(Event(lab_id=lab.id, type=t, weight_g=data.weight_g) for t in types)
    if closing:
        door_closed(db, lab.id, data.weight_g, baseline)
    db.commit()

    return SensorOut(buzzer=alarm)


@router.post("/rfid", response_model=RfidOut, status_code=201)
def post_rfid(data: RfidIn, lab: Lab = Depends(device_lab), db: Session = Depends(get_db)):
    if data.card_uid is not None:
        start_session(db, lab.id, data.card_uid)
        db.commit()
        return RfidOut()
    op = start_operation(db, lab.id, data.rfid_tag)
    db.commit()
    return RfidOut(id=op.id, kind=op.kind)
