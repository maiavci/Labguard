from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StrictBool, StringConstraints, model_validator

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Email = Annotated[str, StringConstraints(
    strip_whitespace=True, to_lower=True, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]
Uid = Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, min_length=1, max_length=64)]
Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]
Weight = Annotated[float, Field(gt=0, le=5000, allow_inf_nan=False)]
Role = Literal["user", "admin"]


class Input(BaseModel):
    # Bilinmeyen alanlar (ör. lab_id) sessizce yok sayılmaz, reddedilir.
    model_config = ConfigDict(extra="forbid")


class Output(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class LoginIn(Input):
    email: Email
    password: Annotated[str, StringConstraints(max_length=128)]


class UserCreate(Input):
    full_name: Name
    email: Email
    password: Password
    role: Role = "user"
    card_uid: Uid | None = None


class UserUpdate(Input):
    # None varsayılanı "gönderilmedi" demektir; yalnızca card_uid açıkça null yapılabilir.
    full_name: Name = None
    role: Role = None
    card_uid: Uid | None = None


class UserOut(Output):
    id: int
    full_name: str
    email: str
    role: str
    card_uid: str | None
    active: bool


class LoginOut(BaseModel):
    token: str
    user: UserOut


class LoginEventOut(Output):
    id: int
    type: str
    user_name: str
    email: str
    created_at: "UtcDatetime"


class EquipmentCreate(Input):
    name: Name
    rfid_tag: Uid
    weight_g: Weight
    location: Name


class EquipmentUpdate(Input):
    name: Name = None
    rfid_tag: Uid = None
    weight_g: Weight = None
    location: Name = None


class EquipmentOut(Output):
    id: int
    name: str
    rfid_tag: str
    weight_g: float
    location: str


# Veritabanı saat dilimsiz UTC saklar; yanıtta "Z" olmazsa tarayıcı yerel saat sanır.
UtcDatetime = Annotated[datetime, AfterValidator(lambda d: d.replace(tzinfo=timezone.utc))]


LoginEventOut.model_rebuild()


class ReadingOut(Output):
    weight_g: float
    distance_mm: float | None
    door_open: bool
    impact: bool
    recorded_at: UtcDatetime


class EventOut(Output):
    id: int
    type: str
    weight_g: float | None
    created_at: UtcDatetime


class EquipmentStatus(BaseModel):
    # rfid_tag bilerek yok: normal kullanıcılar etiket numaralarını görmez.
    id: int
    name: str
    location: str
    weight_g: float
    available: bool
    lost: bool


class LoanOut(BaseModel):
    id: int
    user_id: int
    equipment_name: str
    user_name: str
    taken_at: UtcDatetime
    due_at: UtcDatetime
    returned_at: UtcDatetime | None
    # Yönetici ödüncü kayıp olarak kapattıysa true (ekipman sonradan bulunsa da).
    lost: bool = False


class RfidIn(Input):
    """Bir okutma: ya kullanıcı kartı ya ekipman etiketi."""

    card_uid: Uid | None = None
    rfid_tag: Uid | None = None

    @model_validator(mode="after")
    def _exactly_one(self):
        if (self.card_uid is None) == (self.rfid_tag is None):
            raise ValueError("card_uid ya da rfid_tag alanlarından yalnızca biri gönderilmeli")
        return self


class RfidOut(BaseModel):
    # Kart okutmasında ikisi de boştur; işlem etiket okutulunca oluşur.
    id: int | None = None
    kind: str | None = None


class OperationOut(BaseModel):
    id: int
    kind: str
    status: str
    equipment_name: str
    created_at: UtcDatetime


class AlertOut(Output):
    id: int
    operation_id: int | None
    loan_id: int | None
    expected_change_g: float
    measured_change_g: float
    created_at: UtcDatetime
    resolved_at: UtcDatetime | None
    # Kayıt dışı değişiklikte ekipman bilinmez; kişi yalnızca kart okutulduysa bilinir.
    user_name: str | None = None
    equipment_name: str | None = None


class AlertResolve(Input):
    # true: işlem gerçekten oldu, stoku güncelle. false: stok olduğu gibi kalsın.
    apply_stock: StrictBool


class NotificationOut(BaseModel):
    id: int
    type: str
    message: str
    due_at: UtcDatetime
    created_at: UtcDatetime
    read: bool


Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class ViolationCreate(Input):
    user_id: int
    loan_id: int | None = None
    reason: Reason


class ViolationOut(Output):
    id: int
    user_id: int
    loan_id: int | None
    reason: str
    verified_by: int
    created_at: UtcDatetime


class FreezeLift(Input):
    reason: Reason


class FreezeOut(Output):
    id: int
    user_id: int
    starts_at: UtcDatetime
    ends_at: UtcDatetime
    lifted_at: UtcDatetime | None
    lifted_by: int | None
    lift_reason: str | None


class LoanClose(Input):
    reason: Reason
    lost: StrictBool


class AccountOut(BaseModel):
    violation_count: int
    frozen_until: UtcDatetime | None


class PasswordChange(Input):
    current_password: Annotated[str, StringConstraints(max_length=128)]
    new_password: Password


class PasswordReset(Input):
    password: Password
