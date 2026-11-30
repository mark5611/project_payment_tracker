from datetime import date
from decimal import Decimal
from enum import Enum

from sqlmodel import Field, SQLModel


class Currency(str, Enum):
    HUF = "HUF"
    EUR = "EUR"
    USD = "USD"


# ---------- Jobs ----------

class JobBase(SQLModel):
    task_name: str = Field(min_length=1)
    completion_date: date
    unit_price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    currency: Currency = Field(max_length=3)
    quantity: int = Field(ge=1)


class Job(JobBase, table=True):
    id: int | None = Field(default=None, primary_key=True)


class JobCreate(JobBase):
    pass


class JobRead(JobBase):
    id: int
    total: Decimal  # calculated, not stored


# ---------- Quick prices ----------

class QuickPriceBase(SQLModel):
    amount: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    currency: Currency = Field(max_length=3)


class QuickPrice(QuickPriceBase, table=True):
    id: int | None = Field(default=None, primary_key=True)


class QuickPriceCreate(QuickPriceBase):
    pass


class QuickPriceRead(QuickPriceBase):
    id: int
