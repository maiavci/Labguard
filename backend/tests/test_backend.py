from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal
from app.models import Equipment, Event, Loan, SensorReading, User


def send(client, key="key1", **body):
    return client.post("/api/sensor", json=body, headers={"X-Device-Key": key})


def test_wrong_key_is_rejected(client):
    assert send(client, key="x", weight_g=1, door_open=False).status_code == 401
    assert client.post("/api/sensor", json={"weight_g": 1, "door_open": False}).status_code == 401


def test_bad_data_is_rejected(client):
    assert send(client, weight_g="500", door_open=False).status_code == 422
    assert send(client, weight_g=500, door_open="yes").status_code == 422


def test_events_only_on_change(client):
    assert send(client, weight_g=500, door_open=False).json() == {"buzzer": False}
    assert send(client, weight_g=1999, door_open=True).json() == {"buzzer": False}
    with SessionLocal() as db:
        assert "weight_alarm" not in list(db.scalars(select(Event.type)))
    assert send(client, weight_g=2000, door_open=True).json() == {"buzzer": True}
    with SessionLocal() as db:
        assert list(db.scalars(select(Event.type).where(Event.type == "weight_alarm"))) == ["weight_alarm"]
    assert send(client, weight_g=2001, door_open=True).json() == {"buzzer": True}
    assert send(client, weight_g=2100, door_open=True).json() == {"buzzer": True}
    assert send(client, weight_g=1999, door_open=True).json() == {"buzzer": False}
    with SessionLocal() as db:
        types = sorted(db.scalars(select(Event.type)))
    assert types == ["door_opened", "weight_alarm"]


def test_reading_belongs_to_the_keys_lab(client):
    # Gövdedeki lab_id yok sayılır.
    send(client, key="key2", weight_g=10, door_open=False, lab_id=1)
    with SessionLocal() as db:
        assert list(db.scalars(select(SensorReading.lab_id))) == [2]


def test_due_date_and_lab_isolation(client):
    with SessionLocal() as db:
        db.add(User(id=1, lab_id=1, full_name="A", email="a@test.local", password_hash="x"))
        db.add_all([
            Equipment(id=1, lab_id=1, name="Multimetre", rfid_tag="t1", weight_g=350, location="Dolap 1"),
            Equipment(id=2, lab_id=2, name="Havya", rfid_tag="t2", weight_g=600, location="Dolap 2"),
        ])
        db.commit()

        loan = Loan(lab_id=1, user_id=1, equipment_id=1)
        db.add(loan)
        db.commit()
        assert loan.due_at - loan.taken_at == timedelta(days=15)

        # Lab 1 kullanıcısı Lab 2 ekipmanını alamaz.
        db.add(Loan(lab_id=1, user_id=1, equipment_id=2))
        with pytest.raises(IntegrityError):
            db.commit()
