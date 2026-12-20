from datetime import timedelta

import pytest
from sqlalchemy import select

from app.database import SessionLocal
from app.models import AccountFreeze, CardSession, Equipment, Loan, User, utcnow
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


def rfid(client, key="key1", **body):
    return client.post("/api/rfid", json=body, headers={"X-Device-Key": key})


def card(client, uid="C2", key="key1"):
    return rfid(client, key, card_uid=uid)


def tag(client, uid="T1", key="key1"):
    return rfid(client, key, rfid_tag=uid)


def run(client, headers, before, after):
    """Kart okut, kapağı aç, etiket okut, kapağı kapat."""
    sensor(client, before)
    assert card(client).status_code == 201
    sensor(client, before, door=True)
    res = tag(client)
    assert res.status_code == 201, res.text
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


def alert_list(client, admin):
    return client.get("/api/admin/alerts", headers=admin).json()


def test_rejections(client, lab):
    assert card(client).status_code == 409  # ölçüm yok
    sensor(client, 1000, door=True)
    assert card(client).status_code == 409  # kapak açık
    sensor(client, 1000)
    assert tag(client).status_code == 409  # önce kart
    assert card(client, "YOK").status_code == 404
    assert card(client, key="key2").status_code == 404  # başka laboratuvarın cihazı
    assert rfid(client).status_code == 422
    assert rfid(client, card_uid="C2", rfid_tag="T1").status_code == 422
    assert card(client).status_code == 201
    assert tag(client, "YOK").status_code == 404

    with SessionLocal() as db:
        db.add(AccountFreeze(lab_id=1, user_id=2, ends_at=utcnow() + timedelta(days=10)))
        db.commit()
    assert tag(client).status_code == 403


@pytest.mark.parametrize("after, count", [(650, 1), (990, 0)])
def test_opening_without_tag(client, lab, after, count):
    admin, _, _ = lab
    sensor(client, 1000)
    card(client)
    sensor(client, 1000, door=True)
    sensor(client, after)
    alerts = alert_list(client, admin)
    assert len(alerts) == count and loans() == []
    assert all((a["user_name"], a["operation_id"]) == ("K2", None) for a in alerts)
    assert tag(client).status_code == 409  # oturum kapakla birlikte biter


def test_repeated_and_changed_tag(client, lab):
    _, student, _ = lab
    with SessionLocal() as db:
        db.add(Equipment(id=2, lab_id=1, name="Havya", rfid_tag="T2", weight_g=600,
                         location="Dolap 1"))
        db.commit()
    sensor(client, 1000)
    card(client)
    sensor(client, 1000, door=True)
    first = tag(client).json()
    assert tag(client).json()["id"] == first["id"]
    second = tag(client, "T2").json()
    sensor(client, 400)
    ops = client.get("/api/operations", headers=student).json()
    assert [(o["id"], o["status"]) for o in ops] == [(second["id"], "completed"),
                                                     (first["id"], "cancelled")]


def test_unused_card_expires(client, lab):
    sensor(client, 1000)
    card(client)
    with SessionLocal() as db:
        db.get(CardSession, 1).created_at = utcnow() - timedelta(minutes=6)
        db.commit()
    assert tag(client).status_code == 409


@pytest.mark.parametrize("weight, after, expected", [
    (30, 1000, "mismatch"),   # hiçbir şey alınmadı
    (30, 970, "completed"),
    (30, 960, "mismatch"),    # %10 dışında
    (350, 631, "completed"),  # 19 g sapma
    (350, 625, "mismatch"),   # 25 g sapma: üst sınır 20 g
])
def test_tolerance_scales_with_weight(client, lab, weight, after, expected):
    _, student, _ = lab
    with SessionLocal() as db:
        db.get(Equipment, 1).weight_g = weight
        db.commit()
    assert run(client, student, 1000, after)["status"] == expected


def test_alert_names_person_and_equipment(client, lab):
    admin, student, _ = lab
    run(client, student, 1000, 1000)
    [alert] = client.get("/api/admin/alerts", headers=admin).json()
    assert (alert["user_name"], alert["equipment_name"]) == ("K2", "Multimetre")


def close(client, headers, lost):
    return client.post(f"/api/admin/loans/{loans()[0].id}/close",
                       json={"reason": "deneme", "lost": lost}, headers=headers)


def test_admin_closes_loan_by_hand(client, lab):
    admin, student, _ = lab
    run(client, student, 1000, 650)
    assert close(client, student, False).status_code == 403
    assert close(client, admin, False).status_code == 204
    assert loans()[0].returned_at is not None
    assert close(client, admin, False).status_code == 409
    [item] = client.get("/api/equipment", headers=student).json()
    assert (item["available"], item["lost"]) == (True, False)


def test_lost_equipment_until_found(client, lab):
    admin, student, _ = lab
    run(client, student, 1000, 650)
    found = "/api/admin/equipment/1/found"
    assert client.post(found, headers=admin).status_code == 409
    assert close(client, admin, True).status_code == 204
    [row] = client.get("/api/loans", headers=student).json()
    assert (row["user_id"], row["lost"]) == (2, True)
    [item] = client.get("/api/equipment", headers=student).json()
    assert (item["available"], item["lost"]) == (False, True)
    sensor(client, 650)
    card(client)
    assert tag(client).status_code == 409

    assert client.post(found, headers=student).status_code == 403
    assert client.post(found, headers=admin).status_code == 204
    assert tag(client).json()["kind"] == "borrow"


def test_closing_loan_respects_running_operations(client, lab):
    admin, student, _ = lab
    run(client, student, 1000, 650)
    sensor(client, 650)
    card(client)
    op = tag(client).json()
    assert close(client, admin, False).status_code == 409
    client.post(f"/api/operations/{op['id']}/cancel", headers=student)
    assert close(client, admin, False).status_code == 204


def test_invalid_close_does_not_commit_stock(client, lab):
    sensor(client, 350)
    assert card(client).status_code == 201
    sensor(client, 350, door=True)
    assert tag(client).status_code == 201
    for bad in ({"weight_g": -1}, {"weight_g": 0, "stable": False}):
        res = client.post("/api/sensor", json=dict(door_open=False, **bad),
                          headers={"X-Device-Key": "key1"})
        assert res.status_code == 422
        assert loans() == []
    sensor(client, 0)
    assert len(loans()) == 1
