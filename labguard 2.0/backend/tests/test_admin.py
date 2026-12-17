import pytest

from app.database import SessionLocal
from app.models import User
from app.security import hash_password


@pytest.fixture
def admins(client):
    with SessionLocal() as db:
        for lab in (1, 2):
            db.add(User(lab_id=lab, full_name=f"Admin {lab}", email=f"admin{lab}@test.local",
                        password_hash=hash_password("parola123"), role="admin"))
        db.commit()
    return [login(client, f"admin{lab}@test.local") for lab in (1, 2)]


def login(client, email, password="parola123"):
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['token']}"}


ITEM = {"name": "Multimetre", "rfid_tag": "ab12", "weight_g": 350, "location": "Dolap 1"}
STUDENT = {"full_name": "Öğrenci", "email": "Ogrenci@test.local", "password": "parola123",
           "card_uid": "c1"}


def test_login_and_logout(client, admins):
    bad = {"email": "admin1@test.local", "password": "yanlis"}
    assert client.post("/api/auth/login", json=bad).status_code == 401
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers=admins[0]).json()["role"] == "admin"
    assert client.post("/api/auth/logout", headers=admins[0]).status_code == 204
    assert client.get("/api/auth/me", headers=admins[0]).status_code == 401


def test_admin_creates_user_who_cannot_use_admin_endpoints(client, admins):
    res = client.post("/api/admin/users", json=STUDENT, headers=admins[0])
    assert res.status_code == 201
    assert "password" not in res.text
    assert res.json()["card_uid"] == "C1"
    assert client.post("/api/admin/users", json=STUDENT, headers=admins[0]).status_code == 409

    student = login(client, "ogrenci@test.local")
    assert client.get("/api/admin/users", headers=student).status_code == 403
    assert client.post("/api/admin/equipment", json=ITEM, headers=student).status_code == 403


def test_equipment_and_lab_isolation(client, admins):
    lab1, lab2 = admins
    item = client.post("/api/admin/equipment", json=ITEM, headers=lab1).json()
    url = f"/api/admin/equipment/{item['id']}"

    assert client.patch(url, json={"location": "Dolap 2"}, headers=lab1).json()["location"] == "Dolap 2"
    assert client.patch(url, json={"name": None}, headers=lab1).status_code == 422
    assert client.patch(url, json={"name": "X"}, headers=lab2).status_code == 404
    assert client.get("/api/admin/equipment", headers=lab2).json() == []
    assert [u["email"] for u in client.get("/api/admin/users", headers=lab2).json()] == [
        "admin2@test.local"]
    # lab_id istekle seçilemez.
    assert client.post("/api/admin/equipment", json={**ITEM, "lab_id": 1},
                       headers=lab2).status_code == 422
