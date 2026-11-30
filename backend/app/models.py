from datetime import date, datetime
from decimal import Decimal
from enum import Enum

from sqlmodel import Field, SQLModel, UniqueConstraint


class Currency(str, Enum):
    HUF = "HUF"
    EUR = "EUR"
    USD = "USD"


class Role(str, Enum):
    ADMIN = "admin"
    WORKER = "worker"


# ---------- Companies, users and sign-in ----------

class Company(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    # Lower-cased name: company names are unique and matched regardless of case
    name_key: str = Field(unique=True, index=True)
    created_at: datetime


class User(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("company_id", "username_key", name="uq_user_company_username"),)

    id: int | None = Field(default=None, primary_key=True)
    company_id: int = Field(foreign_key="company.id", index=True)
    username: str
    # Lower-cased username: unique within a company, matched regardless of case
    username_key: str
    email: str | None = None
    role: Role = Field(max_length=10)
    # False = removed by the admin: can't log in, but their jobs and payments are kept
    active: bool = Field(default=True, sa_column_kwargs={"server_default": "1"})
    created_at: datetime


class AuthToken(SQLModel, table=True):
    """A sign-in. Tokens never expire; logging out deletes the token."""
    token: str = Field(primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    created_at: datetime


class CompanyCreate(SQLModel):
    company_name: str = Field(min_length=1, max_length=100)
    username: str = Field(min_length=1, max_length=50)
    email: str | None = Field(default=None, max_length=254)


class LoginIn(SQLModel):
    company_name: str = Field(min_length=1, max_length=100)
    username: str = Field(min_length=1, max_length=50)


class WorkerCreate(SQLModel):
    username: str = Field(min_length=1, max_length=50)
    email: str | None = Field(default=None, max_length=254)


class WorkerUpdate(SQLModel):
    username: str = Field(min_length=1, max_length=50)
    email: str | None = Field(default=None, max_length=254)


class UserRead(SQLModel):
    id: int
    username: str
    email: str | None
    role: Role
    active: bool


class Me(UserRead):
    company_id: int
    company_name: str


class LoginResult(SQLModel):
    token: str
    user: Me


# ---------- Jobs ----------

class JobBase(SQLModel):
    task_name: str = Field(min_length=1)
    completion_date: date
    unit_price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    currency: Currency = Field(max_length=3)
    quantity: int = Field(ge=1)


class Job(JobBase, table=True):
    id: int | None = Field(default=None, primary_key=True)
    # The worker who completed the job
    worker_id: int = Field(foreign_key="user.id", index=True)
    # None = unpaid; set when the admin marks the job as paid
    payment_id: int | None = Field(default=None, foreign_key="payment.id", index=True)


class DetailIn(SQLModel):
    label: str = Field(min_length=1, max_length=100)
    value: str = Field(default="", max_length=1000)


class JobCreate(JobBase):
    details: list[DetailIn] = []


class JobRead(JobBase):
    id: int
    worker_id: int
    worker_name: str
    payment_id: int | None
    details: list[DetailIn]
    total: Decimal  # calculated, not stored


# ---------- Quick prices (each worker has their own) ----------

class QuickPriceBase(SQLModel):
    amount: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    currency: Currency = Field(max_length=3)


class QuickPrice(QuickPriceBase, table=True):
    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)


class QuickPriceCreate(QuickPriceBase):
    pass


class QuickPriceRead(QuickPriceBase):
    id: int


# ---------- Payments (one worker's unpaid jobs at a time) ----------

class Payment(SQLModel, table=True):
    """One 'mark as paid' action, covering every job the worker had unpaid at that moment."""
    id: int | None = Field(default=None, primary_key=True)
    worker_id: int = Field(foreign_key="user.id", index=True)
    paid_at: datetime


class PaymentCreate(SQLModel):
    worker_id: int


class PaymentRead(SQLModel):
    id: int
    worker_id: int
    paid_at: datetime


# ---------- Custom details ----------

class JobDetail(SQLModel, table=True):
    """A label + value pair attached to one job, e.g. 'Location: Main St 12'."""
    id: int | None = Field(default=None, primary_key=True)
    job_id: int = Field(foreign_key="job.id", index=True)
    position: int = 0  # keeps the order the worker entered them in
    label: str
    value: str = ""


class SavedDetail(DetailIn, table=True):
    """A reusable detail card (each worker has their own), saved the first time a detail is used."""
    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)


class SavedDetailRead(DetailIn):
    id: int
