import pytest

from app.database import SessionLocal
from app.models import Equipment, Loan, User, Violation, utcnow
from app.security import hash_password


def login(client, uid):
    res = client.post("/api/auth/login",
                      json={"email": f"k{uid}@test.local", "password": "parola123"})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['token']}"}


@pytest.fixture
def admin(client):
    # 1: yönetici, 2: kullanıcı (laboratuvar 1); 3: laboratuvar 2'nin yöneticisi
    with SessionLocal() as db:
        for uid, lab, role in ((1, 1, "admin"), (2, 1, "user"), (3, 2, "admin")):
            db.add(User(id=uid, lab_id=lab, full_name=f"K{uid}", email=f"k{uid}@test.local",
                        role=role, password_hash=hash_password("parola123")))
        db.commit()
    return login(client, 1)


def test_login_history(client, admin):
    student = login(client, 2)
    bad = {"email": "k2@test.local", "password": "yanlis"}
    assert client.post("/api/auth/login", json=bad).status_code == 401
    assert client.post("/api/auth/logout", headers=student).status_code == 204

    rows = client.get("/api/admin/logins", headers=admin).json()
    assert [(r["type"], r["user_name"]) for r in rows] == [
        ("logout", "K2"), ("login", "K2"), ("login", "K1")]
    assert rows[0]["email"] == "k2@test.local"
    assert rows[0]["created_at"].endswith("Z")
    assert len(client.get("/api/admin/logins?limit=1", headers=admin).json()) == 1
    assert [r["user_name"] for r in
            client.get("/api/admin/logins", headers=login(client, 3)).json()] == ["K3"]
    assert client.get("/api/admin/logins", headers=login(client, 2)).status_code == 403


def test_change_role(client, admin):
    student = login(client, 2)
    url = "/api/admin/users/2"
    assert client.patch(url, json={"role": "admin"}, headers=student).status_code == 403
    assert client.patch(url, json={"role": "admin"}, headers=login(client, 3)).status_code == 404
    assert client.patch(url, json={"role": "patron"}, headers=admin).status_code == 422
    assert client.patch(url, json={"role": None}, headers=admin).status_code == 422

    assert client.patch(url, json={"role": "admin"}, headers=admin).json()["role"] == "admin"
    assert client.get("/api/admin/users", headers=student).status_code == 200
    # Yetki geri alınınca açık oturumda da hemen geçerli olur.
    assert client.patch(url, json={"role": "user"}, headers=admin).json()["role"] == "user"
    assert client.get("/api/admin/users", headers=student).status_code == 403


def test_cannot_change_own_role(client, admin):
    url = "/api/admin/users/1"
    assert client.patch(url, json={"role": "user"}, headers=admin).status_code == 403
    assert client.patch(url, json={"full_name": "Yeni"}, headers=admin).status_code == 200


def test_delete_user(client, admin):
    student = login(client, 2)
    url = "/api/admin/users/2"
    assert client.delete(url, headers=student).status_code == 403
    assert client.delete(url, headers=login(client, 3)).status_code == 404
    assert client.delete("/api/admin/users/1", headers=admin).status_code == 403

    assert client.delete(url, headers=admin).status_code == 204
    assert client.get("/api/auth/me", headers=student).status_code == 401
    assert client.delete(url, headers=admin).status_code == 404
    # Silinen kişinin giriş kaydı durur.
    rows = client.get("/api/admin/logins", headers=admin).json()
    assert "K2" in [r["user_name"] for r in rows]


@pytest.mark.parametrize("history", ["open_loan", "returned_loan", "violation"])
def test_user_with_history_is_not_deleted(client, admin, history):
    student = login(client, 2)
    with SessionLocal() as db:
        if history == "violation":
            db.add(Violation(lab_id=1, user_id=2, reason="geç iade", verified_by=1))
        else:
            db.add(Equipment(id=1, lab_id=1, name="M", rfid_tag="T1", weight_g=350, location="D"))
            db.flush()
            db.add(Loan(lab_id=1, user_id=2, equipment_id=1,
                        returned_at=utcnow() if history == "returned_loan" else None))
        db.commit()
    assert client.delete("/api/admin/users/2", headers=admin).status_code == 409
    # Reddedilen silme oturumu da düşürmez.
    assert client.get("/api/auth/me", headers=student).status_code == 200
