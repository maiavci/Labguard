"""Yeni bir laboratuvar ekler ve ESP32 anahtarını yazdırır.

Kullanım: python -m scripts.create_lab "Elektronik Laboratuvarı"
"""

import secrets
import sys

from app.database import SessionLocal, init_db
from app.models import Lab
from app.security import hash_key


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit('Kullanım: python -m scripts.create_lab "Laboratuvar adı"')

    init_db()
    key = secrets.token_urlsafe(32)
    with SessionLocal() as db:
        lab = Lab(name=sys.argv[1], device_key_hash=hash_key(key))
        db.add(lab)
        db.commit()
        print(f"Laboratuvar eklendi (id={lab.id})")
    print(f"ESP32 cihaz anahtarı (yalnızca bir kez gösterilir): {key}")


if __name__ == "__main__":
    main()
