import pytest

from app.database import SessionLocal
from app.models import User
from app.security import hash_password


@pytest.fixture
def people(client):
    with SessionLocal() as db:
        for uid, lab, role in ((1, 1, "admin"), (2, 1, "user"), (3, 2, "admin")):
            db.add(User(id=uid, lab_id=lab, full_name=f"K{uid}", email=f"k{uid}@test.local",
                        role=role, password_hash=hash_password("parola123")))
        db.commit()

    def login(uid):
        res = client.post("/api/auth/login",
                          json={"email": f"k{uid}@test.local", "password": "parola123"})
        return {"Authorization": f"Bearer {res.json()['token']}"}

    return login(1), login(2), login(3)


def violate(client, headers, user_id=2):
    return client.post("/api/admin/violations", headers=headers,
                       json={"user_id": user_id, "reason": "Geç iade"})


def test_third_violation_freezes_and_admin_can_lift(client, people):
    admin, student, other_admin = people
    for _ in range(2):
        assert violate(client, admin).status_code == 201
    assert client.get("/api/account", headers=student).json() == {
        "violation_count": 2, "frozen_until": None}

    violate(client, admin)
    assert client.get("/api/account", headers=student).json()["frozen_until"].endswith("Z")
    [freeze] = client.get("/api/admin/freezes", headers=admin).json()

    url = f"/api/admin/freezes/{freeze['id']}/lift"
    assert client.post(url, json={"reason": "x"}, headers=student).status_code == 403
    assert client.post(url, json={"reason": "x"}, headers=other_admin).status_code == 404
    assert client.post(url, json={"reason": "  "}, headers=admin).status_code == 422
    assert client.post(url, json={"reason": "Mazeret"}, headers=admin).json()["lift_reason"] == "Mazeret"
    assert client.get("/api/account", headers=student).json()["frozen_until"] is None
    assert client.post(url, json={"reason": "x"}, headers=admin).status_code == 409


def test_other_labs_cannot_record_violations(client, people):
    admin, student, other_admin = people
    assert violate(client, other_admin).status_code == 404
    assert violate(client, student).status_code == 403
    assert client.get("/api/admin/violations", headers=other_admin).json() == []
