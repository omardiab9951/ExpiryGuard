from datetime import date
from pydantic import BaseModel, ConfigDict, Field


class MedicineIn(BaseModel):
    name_en: str = Field(min_length=1, max_length=255)
    name_ar: str | None = Field(default=None, max_length=255)
    active_ingredient: str | None = None
    manufacturer: str | None = Field(default=None, max_length=255)
    unit_price: float = Field(ge=0)
    drug_code: str | None = Field(default=None, max_length=32)
    category: str | None = Field(default=None, max_length=32)
    route_group: str | None = Field(default=None, max_length=32)
    unit: str | None = Field(default=None, max_length=32)
    strength_mg: float | None = Field(default=None, ge=0)


class MedicineOut(MedicineIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class BatchIn(BaseModel):
    medicine_id: int
    batch_code: str = Field(min_length=1, max_length=80)
    quantity: int = Field(ge=0)
    expiry_date: date
    purchase_price: float = Field(ge=0)


class BatchOut(BatchIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class SaleIn(BaseModel):
    medicine_id: int
    batch_id: int | None = None
    quantity: float = Field(gt=0)
    sale_date: date = Field(default_factory=date.today)


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=1, max_length=255)
