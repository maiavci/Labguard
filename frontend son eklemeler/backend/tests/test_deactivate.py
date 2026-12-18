from sqlalchemy import inspect, text

from app.database import SessionLocal, engine, init_db
from app.models import Equipment, Loan, User
from app.security import hash_password


def setup(client):
    with SessionLocal() as db:
        for uid, role in ((1, "admin"), (2, "user")):
            db.add(User(id=uid, lab_id=1, full_name=f"K{uid}", email=f"k{uid}@test.local",
                        role=role, card_uid=f"C{uid}", password_hash=hash_password("parola123")))
        db.add(Equipment(id=1, lab_id=1, name="M", rfid_tag="T1", weight_g=350, location="D"))
        db.commit()


def login(client, uid):
    return client.post("/api/auth/login",
                       json={"email": f"k{uid}@test.local", "password": "parola123"})


def bearer(client, uid):
    return {"Authorization": f"Bearer {login(client, uid).json()['token']}"}


def test_close_and_reopen(client):
    setup(client)
    admin, student = bearer(client, 1), bearer(client, 2)
    url = "/api/admin/users/2/deactivate"
    assert client.post(url, headers=student).status_code == 403
    assert client.post("/api/admin/users/1/deactivate", headers=admin).status_code == 403

    assert client.post(url, headers=admin).json()["active"] is False
    assert client.get("/api/auth/me", headers=student).status_code == 401
    assert login(client, 2).status_code == 401
    scan = client.post("/api/rfid", json={"card_uid": "C2", "rfid_tag": "T1"},
                       headers={"X-Device-Key": "key1"})
    assert scan.status_code == 403

    assert client.post("/api/admin/users/2/activate", headers=admin).json()["active"] is True
    assert login(client, 2).status_code == 200


def test_cannot_close_account_with_open_loan(client):
    setup(client)
    with SessionLocal() as db:
        db.add(Loan(lab_id=1, user_id=2, equipment_id=1))
        db.commit()
    res = client.post("/api/admin/users/2/deactivate", headers=bearer(client, 1))
    assert res.status_code == 409


def test_old_users_table_gets_active_column(client):
    setup(client)
    with engine.begin() as c:
        c.execute(text("ALTER TABLE users DROP COLUMN active"))
    init_db()
    assert "active" in {c["name"] for c in inspect(engine).get_columns("users")}
    assert login(client, 2).status_code == 200
