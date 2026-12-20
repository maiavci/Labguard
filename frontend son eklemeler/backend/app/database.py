import os

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.schema import CreateIndex, CreateTable

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./labguard.db")

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(engine, expire_on_commit=False)


@event.listens_for(engine, "connect")
def _enable_foreign_keys(connection, _record):
    # SQLite yabancı anahtarları varsayılan olarak denetlemez.
    connection.execute("PRAGMA foreign_keys=ON")


class Base(DeclarativeBase):
    pass


def init_db() -> None:
    # Sıra önemli: yeniden kurulan tablo, önce oluşması gereken operations'a bağlanır.
    Base.metadata.create_all(engine)
    _upgrade_alerts()
    _add_user_active()


def _add_user_active() -> None:
    if "active" not in {c["name"] for c in inspect(engine).get_columns("users")}:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE users ADD COLUMN active BOOLEAN NOT NULL DEFAULT 1"))


def _upgrade_alerts() -> None:
    """create_all var olan tabloyu değiştirmez; eski uyarı tablosu yeniden kurulur."""
    name = "verification_alerts"
    inspector = inspect(engine)
    if not inspector.has_table(name):
        return
    old = {c["name"]: c for c in inspector.get_columns(name)}
    if old.get("operation_id", {}).get("nullable"):
        return

    table = Base.metadata.tables[name]
    shared = ", ".join(c.name for c in table.columns if c.name in old)
    statements = [
        f"ALTER TABLE {name} RENAME TO {name}_old",
        *(f"DROP INDEX {i['name']}" for i in inspector.get_indexes(name)),
        str(CreateTable(table).compile(engine)),
        *(str(CreateIndex(i).compile(engine)) for i in table.indexes),
        f"INSERT INTO {name} ({shared}) SELECT {shared} FROM {name}_old",
        f"DROP TABLE {name}_old",
    ]
    # Tek işlemde yapılır: yarıda kalırsa eski tablo olduğu gibi durur.
    connection = engine.raw_connection()
    try:
        connection.executescript("BEGIN;" + ";".join(statements) + ";COMMIT;")
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def get_db():
    with SessionLocal() as session:
        yield session
