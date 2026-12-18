"""Bir laboratuvara yönetici hesabı ekler. Parola ekranda görünmeden sorulur.

Kullanım: python -m scripts.create_admin <lab_id> <e-posta> "Ad Soyad"
"""

import getpass
import sys

from pydantic import ValidationError

from app.database import SessionLocal, init_db
from app.models import Lab, User
from app.schemas import UserCreate
from app.security import hash_password


def main() -> None:
    if len(sys.argv) != 4 or not sys.argv[1].isdigit():
        sys.exit('Kullanım: python -m scripts.create_admin <lab_id> <e-posta> "Ad Soyad"')

    password = getpass.getpass("Parola (en az 8 karakter): ")
    if password != getpass.getpass("Parola (tekrar): "):
        sys.exit("Parolalar aynı değil.")
    try:
        data = UserCreate(email=sys.argv[2], full_name=sys.argv[3], password=password, role="admin")
    except ValidationError as error:
        sys.exit("Geçersiz alan: " + ", ".join(str(e["loc"][0]) for e in error.errors()))

    init_db()
    with SessionLocal() as db:
        if db.get(Lab, int(sys.argv[1])) is None:
            sys.exit("Bu id ile laboratuvar yok. Önce scripts.create_lab çalıştırın.")
        if db.query(User).filter_by(email=data.email).first():
            sys.exit("Bu e-posta zaten kayıtlı.")
        db.add(User(lab_id=int(sys.argv[1]), password_hash=hash_password(password),
                    **data.model_dump(exclude={"password"})))
        db.commit()
    print(f"Yönetici eklendi: {data.email}")


if __name__ == "__main__":
    main()
