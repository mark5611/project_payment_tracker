from datetime import date, datetime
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
    # None = unpaid; set when the admin marks the job as paid
    payment_id: int | None = Field(default=None, foreign_key="payment.id", index=True)


class JobCreate(JobBase):
    pass


class JobRead(JobBase):
    id: int
    payment_id: int | None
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


# ---------- Payments ----------

class Payment(SQLModel, table=True):
    """One 'mark as paid' action, covering every job that was unpaid at that moment."""
    id: int | None = Field(default=None, primary_key=True)
    paid_at: datetime


class PaymentRead(SQLModel):
    id: int
    paid_at: datetime
