from datetime import date, datetime
from decimal import Decimal
from enum import Enum

from sqlmodel import Field, SQLModel, UniqueConstraint

from .passwords import MAX_LENGTH as PASSWORD_MAX, MIN_LENGTH as PASSWORD_MIN


# Input limits, kept in step with the frontend (NewEntry.vue)
MAX_TASK_NAME = 200
MAX_QUANTITY = 1_000_000
MAX_DETAILS = 20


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
    # scrypt hash (see passwords.py); None = an account from before passwords, which sets one at its next login
    password_hash: str | None = None
    created_at: datetime


class AuthToken(SQLModel, table=True):
    """A sign-in. Only a SHA-256 hash of the token is stored, so a copy of the database can't be used to log in.

    Tokens don't expire, but each app load swaps the token for a new one (rotation). The old one is kept
    as "replaced" so that using it again later can be spotted as a stolen copy.
    """
    token_hash: str = Field(primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    created_at: datetime
    # Set when this token was swapped for a new one; None = the current token
    replaced_at: datetime | None = None


class CompanyCreate(SQLModel):
    company_name: str = Field(min_length=1, max_length=100)
    username: str = Field(min_length=1, max_length=50)
    email: str | None = Field(default=None, max_length=254)
    password: str = Field(min_length=PASSWORD_MIN, max_length=PASSWORD_MAX)


class LoginIn(SQLModel):
    company_name: str = Field(min_length=1, max_length=100)
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=PASSWORD_MAX)


class WorkerCreate(SQLModel):
    username: str = Field(min_length=1, max_length=50)
    email: str | None = Field(default=None, max_length=254)
    password: str = Field(min_length=PASSWORD_MIN, max_length=PASSWORD_MAX)


class PasswordSet(SQLModel):
    """An admin setting a worker's password."""
    password: str = Field(min_length=PASSWORD_MIN, max_length=PASSWORD_MAX)


class PasswordChange(SQLModel):
    """A user changing their own password. current_password is only needed if they already have one."""
    current_password: str | None = Field(default=None, max_length=PASSWORD_MAX)
    new_password: str = Field(min_length=PASSWORD_MIN, max_length=PASSWORD_MAX)


class WorkerUpdate(SQLModel):
    username: str = Field(min_length=1, max_length=50)
    email: str | None = Field(default=None, max_length=254)


class UserRead(SQLModel):
    id: int
    username: str
    email: str | None
    role: Role
    active: bool
    has_password: bool


class Me(UserRead):
    company_id: int
    company_name: str


class LoginResult(SQLModel):
    token: str
    user: Me


# ---------- Jobs ----------

class JobBase(SQLModel):
    task_name: str = Field(min_length=1, max_length=MAX_TASK_NAME)
    completion_date: date
    unit_price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    currency: Currency = Field(max_length=3)
    quantity: int = Field(ge=1, le=MAX_QUANTITY)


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
    details: list[DetailIn] = Field(default=[], max_length=MAX_DETAILS)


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
