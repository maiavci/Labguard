"""Veritabanı modelleri. Tüm zamanlar UTC tutulur.

Laboratuvar ayrımı: her tabloda lab_id vardır. Tablolar arası bağlantılar
(id, lab_id) çiftiyle kurulur; böylece bir laboratuvarın kaydı başka bir
laboratuvarın kullanıcısına ya da ekipmanına veritabanı düzeyinde bağlanamaz.
"""

from datetime import datetime, timedelta, timezone

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base

LOAN_DAYS = 15


def utcnow() -> datetime:
    # SQLite saat dilimi saklamadığı için "naive" UTC kullanılır.
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _default_due_at(context) -> datetime:
    return context.get_current_parameters()["taken_at"] + timedelta(days=LOAN_DAYS)


def _same_lab(column: str, table: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint([column, "lab_id"], [f"{table}.id", f"{table}.lab_id"])


class Lab(Base):
    __tablename__ = "labs"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    # ESP32'nin anahtarının SHA-256 özeti; anahtarın kendisi saklanmaz.
    device_key_hash: Mapped[str] = mapped_column(unique=True)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("id", "lab_id"),
        UniqueConstraint("lab_id", "card_uid"),
        CheckConstraint("role IN ('user', 'admin')"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    lab_id: Mapped[int] = mapped_column(ForeignKey("labs.id"), index=True)
    full_name: Mapped[str]
    email: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    role: Mapped[str] = mapped_column(default="user")
    # Kapatılan hesap silinmez; ödünç geçmişi korunur.
    active: Mapped[bool] = mapped_column(default=True, server_default=text("1"))
    card_uid: Mapped[str | None]


class Equipment(Base):
    __tablename__ = "equipment"
    __table_args__ = (
        UniqueConstraint("id", "lab_id"),
        UniqueConstraint("lab_id", "rfid_tag"),
        CheckConstraint("weight_g > 0"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    lab_id: Mapped[int] = mapped_column(ForeignKey("labs.id"), index=True)
    name: Mapped[str]
    rfid_tag: Mapped[str]
    weight_g: Mapped[float]
    location: Mapped[str]


class Loan(Base):
    __tablename__ = "loans"
    __table_args__ = (
        UniqueConstraint("id", "lab_id"),
        _same_lab("user_id", "users"),
        _same_lab("equipment_id", "equipment"),
        # Bir ekipman aynı anda yalnızca bir açık ödünçte olabilir.
        Index(
            "one_open_loan_per_equipment",
            "equipment_id",
            unique=True,
            sqlite_where=text("returned_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    lab_id: Mapped[int] = mapped_column(ForeignKey("labs.id"), index=True)
    user_id: Mapped[int]
    equipment_id: Mapped[int]
    taken_at: Mapped[datetime] = mapped_column(default=utcnow)
    due_at: Mapped[datetime] = mapped_column(default=_default_due_at)
    returned_at: Mapped[datetime | None]


class LoanClosure(Base):
    """Yöneticinin cihaz olmadan elle kapattığı ödünç.

    lost doğru ve found_at boşsa ekipman kayıptır, ödünç verilemez.
    """

    __tablename__ = "loan_closures"
    __table_args__ = (
        _same_lab("loan_id", "loans"),
        _same_lab("closed_by", "users"),
    )

    loan_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    lab_id: Mapped[int] = mapped_column(ForeignKey("labs.id"), index=True)
    closed_by: Mapped[int]
    reason: Mapped[str]
    lost: Mapped[bool]
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    found_at: Mapped[datetime | None]


class SensorReading(Base):
    __tablename__ = "sensor_readings"
    __table_args__ = (Index("readings_by_lab", "lab_id", "id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    lab_id: Mapped[int] = mapped_column(ForeignKey("labs.id"))
    weight_g: Mapped[float]
    distance_mm: Mapped[float | None]
    door_open: Mapped[bool]
    impact: Mapped[bool] = mapped_column(default=False)
    recorded_at: Mapped[datetime] = mapped_column(default=utcnow)


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint("type IN ('door_opened', 'door_closed', 'impact', 'weight_alarm')"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    lab_id: Mapped[int] = mapped_column(ForeignKey("labs.id"), index=True)
    type: Mapped[str]
    weight_g: Mapped[float | None]
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class VerificationAlert(Base):
    """Ağırlık değişimi beklenenle uyuşmadığında açılır.

    operation_id boşsa etiket okutulmadan ağırlık değişmiştir; kart okutulduysa
    user_id o kişiyi gösterir.
    """

    __tablename__ = "verification_alerts"
    __table_args__ = (
        _same_lab("operation_id", "operations"),
        _same_lab("loan_id", "loans"),
        _same_lab("user_id", "users"),
        _same_lab("resolved_by", "users"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    lab_id: Mapped[int] = mapped_column(ForeignKey("labs.id"), index=True)
    operation_id: Mapped[int | None]
    user_id: Mapped[int | None]
    # Uyuşmayan bir ödünç alma işleminde henüz ödünç kaydı yoktur.
    loan_id: Mapped[int | None]
    expected_change_g: Mapped[float]
    measured_change_g: Mapped[float]
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    resolved_at: Mapped[datetime | None]
    resolved_by: Mapped[int | None]


class Violation(Base):
    __tablename__ = "violations"
    __table_args__ = (
        _same_lab("user_id", "users"),
        _same_lab("loan_id", "loans"),
        _same_lab("verified_by", "users"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    lab_id: Mapped[int] = mapped_column(ForeignKey("labs.id"), index=True)
    user_id: Mapped[int]
    loan_id: Mapped[int | None]
    reason: Mapped[str]
    verified_by: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class AccountFreeze(Base):
    __tablename__ = "account_freezes"
    __table_args__ = (
        _same_lab("user_id", "users"),
        _same_lab("lifted_by", "users"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    lab_id: Mapped[int] = mapped_column(ForeignKey("labs.id"), index=True)
    user_id: Mapped[int]
    starts_at: Mapped[datetime] = mapped_column(default=utcnow)
    ends_at: Mapped[datetime]
    lifted_at: Mapped[datetime | None]
    lifted_by: Mapped[int | None]
    lift_reason: Mapped[str | None]


class UserSession(Base):
    __tablename__ = "sessions"
    __table_args__ = (_same_lab("user_id", "users"),)

    token_hash: Mapped[str] = mapped_column(primary_key=True)
    lab_id: Mapped[int] = mapped_column(ForeignKey("labs.id"))
    user_id: Mapped[int]
    expires_at: Mapped[datetime]


class LoginEvent(Base):
    """Giriş/çıkış kaydı. Kullanıcıya bağlanmaz, ad ve e-posta o anki haliyle
    saklanır: hesap silinse de kayıt kalır."""

    __tablename__ = "login_events"
    __table_args__ = (CheckConstraint("type IN ('login', 'logout')"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    lab_id: Mapped[int] = mapped_column(ForeignKey("labs.id"), index=True)
    type: Mapped[str]
    user_name: Mapped[str]
    email: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class Operation(Base):
    """RFID okutmasıyla başlayan ödünç alma / iade girişimi (bkz. loans.py)."""

    __tablename__ = "operations"
    __table_args__ = (
        UniqueConstraint("id", "lab_id"),
        _same_lab("user_id", "users"),
        _same_lab("equipment_id", "equipment"),
        CheckConstraint("kind IN ('borrow', 'return')"),
        CheckConstraint("status IN ('awaiting_confirm', 'awaiting_door', 'completed',"
                        " 'mismatch', 'cancelled', 'expired')"),
        # Tek terazi olduğu için aynı anda tek işlem doğrulanabilir.
        Index("one_door_wait_per_lab", "lab_id", unique=True,
              sqlite_where=text("status = 'awaiting_door'")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    lab_id: Mapped[int] = mapped_column(ForeignKey("labs.id"), index=True)
    user_id: Mapped[int]
    equipment_id: Mapped[int]
    kind: Mapped[str]
    status: Mapped[str] = mapped_column(default="awaiting_door")
    weight_before_g: Mapped[float | None]
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    confirmed_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]


class CardSession(Base):
    """Kartını okutan ve henüz kapağı kapatmamış kullanıcı. Tek dolap: en fazla bir kayıt."""

    __tablename__ = "card_sessions"
    __table_args__ = (_same_lab("user_id", "users"),)

    lab_id: Mapped[int] = mapped_column(ForeignKey("labs.id"), primary_key=True)
    user_id: Mapped[int]
    weight_g: Mapped[float]
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        _same_lab("user_id", "users"),
        _same_lab("loan_id", "loans"),
        UniqueConstraint("loan_id", "type"),
        CheckConstraint("type IN ('borrowed', 'due_reminder', 'thanks')"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    lab_id: Mapped[int] = mapped_column(ForeignKey("labs.id"))
    user_id: Mapped[int] = mapped_column(index=True)
    loan_id: Mapped[int]
    type: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    read_at: Mapped[datetime | None]
