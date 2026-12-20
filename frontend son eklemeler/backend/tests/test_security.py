import pytest

from app.database import SessionLocal
from app.models import User
from app.security import hash_password


@pytest.fixture
def users(client):
    with SessionLocal() as db:
        for uid, role in ((1, "admin"), (2, "user")):
            db.add(User(id=uid, lab_id=1, full_name=f"K{uid}", email=f"k{uid}@test.local",
                        role=role, password_hash=hash_password("parola123")))
        db.commit()


def login(client, uid, password="parola123"):
    return client.post("/api/auth/login",
                       json={"email": f"k{uid}@test.local", "password": password})


def bearer(client, uid, password="parola123"):
    return {"Authorization": f"Bearer {login(client, uid, password).json()['token']}"}


def test_too_many_failures_are_blocked(client, users):
    for _ in range(5):
        assert login(client, 2, "yanlis").status_code == 401
    assert login(client, 2).status_code == 429
    assert login(client, 1).status_code == 200  # başka hesap etkilenmez


def test_change_own_password_closes_other_sessions(client, users):
    current, other = bearer(client, 2), bearer(client, 2)
    body = {"current_password": "yanlis", "new_password": "yeniparola1"}
    assert client.post("/api/auth/password", json=body, headers=current).status_code == 403
    body["current_password"] = "parola123"
    assert client.post("/api/auth/password", json=body, headers=current).status_code == 204
    assert client.get("/api/auth/me", headers=current).status_code == 200
    assert client.get("/api/auth/me", headers=other).status_code == 401
    assert login(client, 2, "yeniparola1").status_code == 200


def test_admin_resets_password(client, users):
    admin, student = bearer(client, 1), bearer(client, 2)
    url = "/api/admin/users/2/password"
    assert client.post(url, json={"password": "sifirlandi1"}, headers=student).status_code == 403
    assert client.post(url, json={"password": "sifirlandi1"}, headers=admin).status_code == 204
    assert client.get("/api/auth/me", headers=student).status_code == 401
    assert login(client, 2, "sifirlandi1").status_code == 200
