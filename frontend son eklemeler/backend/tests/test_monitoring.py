from app.database import SessionLocal
from app.models import Equipment, Loan, User
from app.routes.monitoring import collect_updates
from app.security import hash_key, hash_password


def add_user(client, lab, role, email):
    with SessionLocal() as db:
        user = User(lab_id=lab, full_name=email, email=email, role=role,
                    password_hash=hash_password("parola123"))
        db.add(user)
        db.commit()
        user_id = user.id
    token = client.post("/api/auth/login",
                        json={"email": email, "password": "parola123"}).json()["token"]
    return user_id, token, {"Authorization": f"Bearer {token}"}


def send(client, key="key1", **body):
    client.post("/api/sensor", json={"weight_g": 500, "door_open": False, **body},
                headers={"X-Device-Key": key})


def test_status_and_events(client):
    _, _, admin = add_user(client, 1, "admin", "a@test.local")
    _, _, student = add_user(client, 1, "user", "u@test.local")
    _, _, other = add_user(client, 2, "admin", "b@test.local")
    assert client.get("/api/status", headers=student).json() is None

    send(client, impact=True)
    status = client.get("/api/status", headers=student).json()
    assert status["weight_g"] == 500
    assert status["recorded_at"].endswith("Z")
    assert [e["type"] for e in client.get("/api/events", headers=admin).json()] == ["impact"]
    assert client.get("/api/events", headers=student).status_code == 403
    assert client.get("/api/readings", headers=other).json() == []
    assert client.get("/api/status").status_code == 401


def test_equipment_search_and_loan_history(client):
    _, _, admin = add_user(client, 1, "admin", "a@test.local")
    first, _, student = add_user(client, 1, "user", "u@test.local")
    _, _, second = add_user(client, 1, "user", "v@test.local")
    with SessionLocal() as db:
        db.add(Equipment(id=1, lab_id=1, name="İnce Uçlu Havya", rfid_tag="T1",
                         weight_g=200, location="Dolap 1"))
        db.commit()
        db.add(Loan(lab_id=1, user_id=first, equipment_id=1))
        db.commit()

    found = client.get("/api/equipment", params={"q": "ince"}, headers=second).json()
    assert [(e["name"], e["available"]) for e in found] == [("İnce Uçlu Havya", False)]
    assert "rfid_tag" not in found[0]
    assert len(client.get("/api/loans", headers=student).json()) == 1
    assert len(client.get("/api/loans", headers=admin).json()) == 1
    assert client.get("/api/loans", headers=second).json() == []


def test_live_updates(client):
    _, token, admin = add_user(client, 1, "admin", "a@test.local")
    cursor: dict = {}
    send(client)
    assert collect_updates(hash_key(token), cursor) == []

    send(client, key="key2", impact=True)  # başka laboratuvar
    send(client, door_open=True)
    assert [name for name, _ in collect_updates(hash_key(token), cursor)] == ["reading", "event"]

    client.post("/api/auth/logout", headers=admin)
    assert collect_updates(hash_key(token), cursor) is None
