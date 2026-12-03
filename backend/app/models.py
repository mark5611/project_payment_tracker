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


class Language(str, Enum):
    EN = "en"
    DE = "de"
    HU = "hu"


class NotifyStyle(str, Enum):
    """How an admin hears about new entries."""
    EACH = "each"      # one email per entry
    HOURLY = "hourly"  # one summary per hour
    DAILY = "daily"    # one summary per day, at digest_hour


# ---------- Companies, users and sign-in ----------

class Company(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    # Lower-cased name: company names are unique and matched regardless of case
    name_key: str = Field(unique=True, index=True)
    created_at: datetime


class User(SQLModel, table=True):
    """An account. Admins run exactly one company (company_id); workers join any number of companies
    through Membership and have no company_id."""
    id: int | None = Field(default=None, primary_key=True)
    company_id: int | None = Field(default=None, foreign_key="company.id", index=True)
    username: str
    # Lower-cased username: unique across the whole app, matched regardless of case
    username_key: str = Field(unique=True, index=True)
    # Only a confirmed address is stored here; a new one waits in EmailVerification until its link is clicked
    email: str | None = None
    role: Role = Field(max_length=10)
    # False = account switched off (no longer used by the app itself; kept for old rows)
    active: bool = Field(default=True, sa_column_kwargs={"server_default": "1"})
    # scrypt hash (see passwords.py); None = an account from before passwords, which sets one at its next login
    password_hash: str | None = None
    created_at: datetime

    # ----- Account settings and email notifications -----
    language: Language = Field(default=Language.EN, max_length=2, sa_column_kwargs={"server_default": "EN"})
    # Ticked "receive email notifications" (only possible with a confirmed email)
    notify: bool = Field(default=False, sa_column_kwargs={"server_default": "0"})
    # Admins only
    notify_style: NotifyStyle = Field(default=NotifyStyle.EACH, max_length=10, sa_column_kwargs={"server_default": "EACH"})
    digest_hour: int = Field(default=18, ge=0, le=23, sa_column_kwargs={"server_default": "18"})
    # Jobs created up to this moment are already covered by a summary
    digest_covered_until: datetime | None = None
    # Secret part of the unsubscribe link in every email
    unsubscribe_key: str | None = None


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


class MembershipStatus(str, Enum):
    INVITED = "invited"   # the company asked; the worker hasn't answered
    ACTIVE = "active"     # works for the company
    REFUSED = "refused"   # said no to the invite
    LEFT = "left"         # left the company
    REMOVED = "removed"   # removed by the company admin
    CANCELLED = "cancelled"  # the admin took the invite back


class Membership(SQLModel, table=True):
    """One worker and one company. A single row per pair, updated as invites are sent and answered."""
    __table_args__ = (UniqueConstraint("company_id", "user_id", name="uq_membership_company_user"),)

    id: int | None = Field(default=None, primary_key=True)
    company_id: int = Field(foreign_key="company.id", index=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    status: MembershipStatus = Field(max_length=10)
    invited_at: datetime
    # The one reminder a company may send for an unanswered invite
    reminded_at: datetime | None = None
    # When the worker answered (or left / was removed)
    responded_at: datetime | None = None
    # Set once the worker has joined: from then on the company keeps seeing (and can pay) their jobs
    joined_at: datetime | None = None
    # The worker blocked this company: no more invites from it
    blocked: bool = Field(default=False, sa_column_kwargs={"server_default": "0"})


class PasswordReset(SQLModel, table=True):
    """A "forgot password" link waiting to be used. Only the link's hash is stored."""
    token_hash: str = Field(primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    expires_at: datetime


class EmailVerification(SQLModel, table=True):
    """A new email address waiting for its confirmation link to be clicked. Only the link's hash is stored."""
    token_hash: str = Field(primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    email: str
    expires_at: datetime


class EmailKind(str, Enum):
    PAYMENT = "payment"  # to a worker: their jobs were marked as paid
    JOB = "job"          # to an admin: a worker made a new entry
    DIGEST = "digest"    # to an admin: hourly or daily summary of new entries


class OutboxEmail(SQLModel, table=True):
    """A notification waiting to be sent. The text is written at sending time, from what still exists then:
    an undone payment or a deleted job means nothing is sent."""
    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    kind: EmailKind = Field(max_length=10)
    payment_id: int | None = None
    job_id: int | None = None
    # Digests: the jobs created in (covers_from, covers_until]
    covers_from: datetime | None = None
    covers_until: datetime | None = None
    send_after: datetime = Field(index=True)
    attempts: int = 0
    last_error: str | None = None
    created_at: datetime


class WorkerRegister(SQLModel):
    username: str = Field(min_length=1, max_length=50)
    email: str | None = Field(default=None, max_length=254)
    password: str = Field(min_length=PASSWORD_MIN, max_length=PASSWORD_MAX)
    language: "Language" = Language.EN


class CompanyCreate(SQLModel):
    company_name: str = Field(min_length=1, max_length=100)
    username: str = Field(min_length=1, max_length=50)
    email: str | None = Field(default=None, max_length=254)
    password: str = Field(min_length=PASSWORD_MIN, max_length=PASSWORD_MAX)
    # The language the app is shown in, so the confirmation email matches it
    language: "Language" = Language.EN


class LoginIn(SQLModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=PASSWORD_MAX)


class InviteIn(SQLModel):
    username: str = Field(min_length=1, max_length=50)


class ForgotIn(SQLModel):
    username: str = Field(min_length=1, max_length=50)


class ResetIn(SQLModel):
    token: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=PASSWORD_MIN, max_length=PASSWORD_MAX)


class UserFound(SQLModel):
    """A search result for an admin: a worker account and where it stands with the admin's company."""
    id: int
    username: str
    # None = no relation yet; otherwise the membership status
    status: "MembershipStatus | None"


class MemberRead(SQLModel):
    """A worker as the company admin sees them."""
    id: int  # the worker's user id
    username: str
    status: "MembershipStatus"
    invited_at: datetime
    reminded_at: datetime | None
    responded_at: datetime | None
    joined: bool


class CompanyMembership(SQLModel):
    """A company as the worker sees it (their invites and the companies they work for)."""
    company_id: int
    company_name: str
    status: "MembershipStatus"
    invited_at: datetime
    reminded_at: datetime | None
    joined: bool
    # The worker blocked this company's invites
    blocked: bool


class PasswordChange(SQLModel):
    """A user changing their own password. current_password is only needed if they already have one."""
    current_password: str | None = Field(default=None, max_length=PASSWORD_MAX)
    new_password: str = Field(min_length=PASSWORD_MIN, max_length=PASSWORD_MAX)


class UserRead(SQLModel):
    id: int
    username: str
    email: str | None
    role: Role
    active: bool
    has_password: bool


class Me(UserRead):
    # Admins only: the company they run
    company_id: int | None
    company_name: str | None
    language: Language
    notify: bool
    notify_style: NotifyStyle
    digest_hour: int
    # A new address waiting for its confirmation link, if any
    pending_email: str | None


class AccountUpdate(SQLModel):
    """Any of these can be sent; missing ones stay as they are."""
    language: Language | None = None
    notify: bool | None = None
    notify_style: NotifyStyle | None = None
    digest_hour: int | None = Field(default=None, ge=0, le=23)


class EmailChange(SQLModel):
    # None or "" removes the email (and turns notifications off)
    email: str | None = Field(default=None, max_length=254)


class TokenIn(SQLModel):
    token: str = Field(min_length=1, max_length=200)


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
    # When the entry was made (None for entries from before this was recorded)
    created_at: datetime | None = Field(default=None, index=True)
    # The worker who completed the job, and the company it was done for
    worker_id: int = Field(foreign_key="user.id", index=True)
    company_id: int = Field(foreign_key="company.id", index=True)
    # None = unpaid; set when the admin marks the job as paid
    payment_id: int | None = Field(default=None, foreign_key="payment.id", index=True)
    # Goes up by one with every edit, so a payment can check the admin saw the latest version
    revision: int = Field(default=0, sa_column_kwargs={"server_default": "0"})


class DetailIn(SQLModel):
    label: str = Field(min_length=1, max_length=100)
    value: str = Field(default="", max_length=1000)


class JobCreate(JobBase):
    # Required for new entries; an edit keeps the entry's company
    company_id: int | None = None
    details: list[DetailIn] = Field(default=[], max_length=MAX_DETAILS)


class JobRead(JobBase):
    id: int
    worker_id: int
    worker_name: str
    company_id: int
    company_name: str
    payment_id: int | None
    revision: int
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
    company_id: int = Field(foreign_key="company.id", index=True)
    paid_at: datetime


class PaymentCreate(SQLModel):
    worker_id: int
    # How many unpaid jobs the admin saw; if the server has a different number, nothing is paid
    expected_count: int | None = None
    # The unpaid jobs the admin saw, as {job id: revision}; any difference (new, deleted or edited) pays nothing
    expected_jobs: dict[int, int] | None = Field(default=None, max_length=10_000)


class PaymentRead(SQLModel):
    id: int
    worker_id: int
    company_id: int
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
