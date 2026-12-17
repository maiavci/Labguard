from datetime import timedelta

import pytest
from sqlalchemy import select

from app.database import SessionLocal
from app.models import AccountFreeze, Equipment, Loan, Operation, User, utcnow
from app.security import hash_password


@pytest.fixture
def lab(client):
    with SessionLocal() as db:
        for uid, role, card in ((1, "admin", None), (2, "user", "C2"), (3, "user", "C3")):
            db.add(User(id=uid, lab_id=1, full_name=f"K{uid}", email=f"k{uid}@test.local",
                        role=role, card_uid=card, password_hash=hash_password("parola123")))
        db.add(Equipment(id=1, lab_id=1, name="Multimetre", rfid_tag="T1", weight_g=350,
                         location="Dolap 1"))
        db.commit()

    def login(uid):
        res = client.post("/api/auth/login",
                          json={"email": f"k{uid}@test.local", "password": "parola123"})
        return {"Authorization": f"Bearer {res.json()['token']}"}

    return login(1), login(2), login(3)


def sensor(client, weight, door=False):
    client.post("/api/sensor", json={"weight_g": weight, "door_open": door},
                headers={"X-Device-Key": "key1"})


def scan(client, card="C2", tag="T1", key="key1"):
    return client.post("/api/rfid", json={"card_uid": card, "rfid_tag": tag},
                       headers={"X-Device-Key": key})


def run(client, headers, before, after):
    """Okut, onayla, kapağı aç-kapat."""
    sensor(client, before)
    op = scan(client).json()
    res = client.post(f"/api/operations/{op['id']}/confirm", headers=headers)
    assert res.status_code == 200, res.text
    sensor(client, before, door=True)
    sensor(client, after)
    return client.get("/api/operations", headers=headers).json()[0]


def loans():
    with SessionLocal() as db:
        return db.scalars(select(Loan)).all()


def test_borrow_then_return(client, lab):
    _, student, _ = lab
    assert run(client, student, 1000, 660)["status"] == "completed"  # 10 g sapma
    assert loans()[0].returned_at is None
    done = run(client, student, 660, 1010)
    assert (done["kind"], done["status"]) == ("return", "completed")
    assert loans()[0].returned_at is not None


def test_mismatch_keeps_stock_until_admin_decides(client, lab):
    admin, student, _ = lab
    assert run(client, student, 1000, 1000)["status"] == "mismatch"
    assert loans() == []
    alert = client.get("/api/admin/alerts", headers=admin).json()[0]
    assert (alert["expected_change_g"], alert["measured_change_g"]) == (-350, 0)

    url = f"/api/admin/alerts/{alert['id']}/resolve"
    assert client.post(url, json={"apply_stock": True}, headers=student).status_code == 403
    assert client.post(url, json={"apply_stock": True}, headers=admin).status_code == 200
    assert len(loans()) == 1
    assert client.post(url, json={"apply_stock": True}, headers=admin).status_code == 409


def test_rejections(client, lab):
    _, student, other = lab
    assert scan(client, card="YOK").status_code == 404
    assert scan(client, key="key2").status_code == 404  # başka laboratuvarın cihazı

    op = scan(client).json()
    confirm = f"/api/operations/{op['id']}/confirm"
    assert client.post(confirm, headers=student).status_code == 409  # ölçüm yok
    assert client.post(confirm, headers=other).status_code == 404  # başkasının işlemi
    sensor(client, 1000, door=True)
    assert client.post(confirm, headers=student).status_code == 409  # kapak açık

    with SessionLocal() as db:
        db.add(AccountFreeze(lab_id=1, user_id=2, ends_at=utcnow() + timedelta(days=10)))
        db.commit()
    assert scan(client).status_code == 403


def test_one_at_a_time_and_timeout(client, lab):
    _, student, other = lab
    with SessionLocal() as db:
        db.add(Equipment(id=2, lab_id=1, name="Havya", rfid_tag="T2", weight_g=600,
                         location="Dolap 1"))
        db.commit()
    sensor(client, 1000)
    first = scan(client).json()
    second = scan(client, card="C3", tag="T2").json()
    assert client.post(f"/api/operations/{first['id']}/confirm", headers=student).status_code == 200
    assert client.post(f"/api/operations/{second['id']}/confirm", headers=other).status_code == 409

    with SessionLocal() as db:
        db.get(Operation, first["id"]).confirmed_at = utcnow() - timedelta(minutes=6)
        db.commit()
    assert client.get("/api/operations", headers=student).json()[0]["status"] == "expired"
    assert client.post(f"/api/operations/{second['id']}/confirm", headers=other).status_code == 200
