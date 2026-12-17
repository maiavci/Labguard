from datetime import timedelta

from app.database import SessionLocal
from app.loans import apply_stock
from app.models import Equipment, Operation, User, utcnow
from app.security import hash_password


def setup(client):
    with SessionLocal() as db:
        for uid in (1, 2):
            db.add(User(id=uid, lab_id=1, full_name=f"K{uid}", email=f"k{uid}@test.local",
                        password_hash=hash_password("parola123")))
        db.add(Equipment(id=1, lab_id=1, name="Multimetre", rfid_tag="T1", weight_g=350,
                         location="Dolap 1"))
        db.commit()
    headers = []
    for uid in (1, 2):
        res = client.post("/api/auth/login",
                          json={"email": f"k{uid}@test.local", "password": "parola123"})
        headers.append({"Authorization": f"Bearer {res.json()['token']}"})
    return headers


def move(kind, at):
    with SessionLocal() as db:
        op = Operation(lab_id=1, user_id=1, equipment_id=1, kind=kind, status="completed",
                       finished_at=at)
        db.add(op)
        db.flush()
        apply_stock(db, op)
        db.commit()


def types(client, headers):
    return [n["type"] for n in client.get("/api/notifications", headers=headers).json()]


def test_reminder_once_on_last_day(client):
    me, other = setup(client)
    move("borrow", utcnow() - timedelta(days=13))
    assert types(client, me) == ["borrowed"]

    move("return", utcnow())
    move("borrow", utcnow() - timedelta(days=14, hours=1))
    assert types(client, me).count("due_reminder") == 1
    assert types(client, me).count("due_reminder") == 1
    assert types(client, other) == []

    first = client.get("/api/notifications", headers=me).json()[0]
    url = f"/api/notifications/{first['id']}/read"
    assert client.post(url, headers=other).status_code == 404
    assert client.post(url, headers=me).status_code == 204
    assert client.get("/api/notifications", headers=me).json()[0]["read"] is True


def test_thanks_only_when_on_time(client):
    me, _ = setup(client)
    move("borrow", utcnow() - timedelta(days=30))
    move("return", utcnow())
    assert "thanks" not in types(client, me)

    move("borrow", utcnow() - timedelta(days=2))
    move("return", utcnow())
    assert types(client, me).count("thanks") == 1
