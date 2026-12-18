import os
import tempfile

# app içe aktarılmadan önce ayarlanmalı: testler gerçek veritabanına dokunmaz.
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"

import pytest
from fastapi.testclient import TestClient

from app import rate_limit
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import Lab
from app.security import hash_key


@pytest.fixture
def client():
    rate_limit.clear()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        db.add_all([
            Lab(id=1, name="Lab 1", device_key_hash=hash_key("key1")),
            Lab(id=2, name="Lab 2", device_key_hash=hash_key("key2")),
        ])
        db.commit()
    with TestClient(app) as c:
        yield c
