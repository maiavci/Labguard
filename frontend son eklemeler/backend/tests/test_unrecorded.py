from sqlalchemy import inspect, select, text

from app.database import SessionLocal, engine, init_db
from app.models import User, VerificationAlert
from app.security import hash_password


def sensor(client, weight, door=False):
    client.post("/api/sensor", json={"weight_g": weight, "door_open": door},
                headers={"X-Device-Key": "key1"})


def alerts():
    with SessionLocal() as db:
        return db.scalars(select(VerificationAlert)).all()


def test_change_without_operation_raises_alert(client):
    with SessionLocal() as db:
        db.add(User(lab_id=1, full_name="A", email="a@test.local", role="admin",
                    password_hash=hash_password("parola123")))
        db.commit()
    token = client.post("/api/auth/login",
                        json={"email": "a@test.local", "password": "parola123"}).json()["token"]
    admin = {"Authorization": f"Bearer {token}"}

    sensor(client, 1000)
    sensor(client, 900, door=True)  # kapak açıkken dalgalanma
    sensor(client, 990)             # tolerans içinde
    assert alerts() == []

    sensor(client, 990, door=True)
    sensor(client, 400, door=True)
    sensor(client, 640)
    [alert] = client.get("/api/admin/alerts", headers=admin).json()
    assert (alert["operation_id"], alert["measured_change_g"]) == (None, -350)

    url = f"/api/admin/alerts/{alert['id']}/resolve"
    assert client.post(url, json={"apply_stock": True}, headers=admin).status_code == 409
    assert client.post(url, json={"apply_stock": False}, headers=admin).status_code == 200


def test_old_alert_table_is_upgraded_without_losing_rows(client):
    with engine.begin() as c:
        c.execute(text("INSERT INTO users (id, lab_id, full_name, email, password_hash, role)"
                       " VALUES (1, 1, 'A', 'a@x.local', 'x', 'user')"))
        c.execute(text("INSERT INTO equipment (id, lab_id, name, rfid_tag, weight_g, location)"
                       " VALUES (1, 1, 'M', 'T', 350, 'D')"))
        c.execute(text("INSERT INTO operations (id, lab_id, user_id, equipment_id, kind, status,"
                       " created_at) VALUES (1, 1, 1, 1, 'borrow', 'mismatch', '2026-12-14 10:00:00')"))
    with engine.begin() as c:
        c.execute(text("DROP TABLE verification_alerts"))
        c.execute(text(
            "CREATE TABLE verification_alerts (id INTEGER PRIMARY KEY, lab_id INTEGER NOT NULL,"
            " operation_id INTEGER NOT NULL, loan_id INTEGER, expected_change_g FLOAT NOT NULL,"
            " measured_change_g FLOAT NOT NULL, created_at DATETIME NOT NULL,"
            " resolved_at DATETIME, resolved_by INTEGER)"))
        c.execute(text("CREATE INDEX ix_verification_alerts_lab_id ON verification_alerts (lab_id)"))
        c.execute(text("INSERT INTO verification_alerts VALUES"
                       " (7, 1, 1, NULL, -350, 0, '2026-12-14 10:00:00', NULL, NULL)"))

    init_db()
    columns = {c["name"]: c for c in inspect(engine).get_columns("verification_alerts")}
    assert columns["operation_id"]["nullable"]
    assert [a.id for a in alerts()] == [7]


def test_upgrade_from_database_without_operations_table(client):
    with engine.begin() as c:
        c.execute(text("DROP TABLE verification_alerts"))
        c.execute(text("DROP TABLE operations"))
        c.execute(text(
            "CREATE TABLE verification_alerts (id INTEGER PRIMARY KEY, lab_id INTEGER NOT NULL,"
            " loan_id INTEGER NOT NULL, expected_change_g FLOAT NOT NULL,"
            " measured_change_g FLOAT NOT NULL, created_at DATETIME NOT NULL,"
            " resolved_at DATETIME, resolved_by INTEGER)"))

    init_db()
    inspector = inspect(engine)
    assert inspector.has_table("operations")
    assert "operation_id" in {c["name"] for c in inspector.get_columns("verification_alerts")}
