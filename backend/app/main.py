import asyncio
import contextlib
import os
from contextlib import asynccontextmanager

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException
from sqlmodel import Session, col, select

from . import account, changes, edits, emails, members, web
from .settings import PRODUCTION

from .auth import (
    AdminUser,
    CurrentToken,
    CurrentUser,
    SessionDep,
    WorkerUser,
    active_company_ids,
    clean_email,
    clean_name,
    find_company,
    find_user,
    end_other_sign_ins,
    issue_token,
    limit_login,
    limit_password_change,
    limit_register,
    membership,
    name_key,
    now,
    rotate_token,
    to_me,
    visible_company_ids,
)
from .passwords import DUMMY_HASH, MIN_LENGTH as PASSWORD_MIN, hash_password, verify_password
from .models import (
    Company,
    CompanyCreate,
    DetailIn,
    Job,
    JobCreate,
    JobDetail,
    JobRead,
    LoginIn,
    LoginResult,
    PasswordChange,
    Me,
    Payment,
    PaymentCreate,
    PaymentRead,
    QuickPrice,
    QuickPriceCreate,
    QuickPriceRead,
    Role,
    SavedDetail,
    SavedDetailRead,
    User,
    WorkerRegister,
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Runs the background email sender while the server is up (EMAIL_SENDER=0 turns it off, e.g. for tests)."""
    task = None
    if os.environ.get("EMAIL_SENDER", "1") != "0":
        task = asyncio.create_task(emails.run_forever())
    yield
    if task is not None:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


# The API description pages (/docs, /redoc, /openapi.json) are only for development
app = FastAPI(
    title="Settled API",
    lifespan=lifespan,
    docs_url=None if PRODUCTION else "/docs",
    redoc_url=None if PRODUCTION else "/redoc",
    openapi_url=None if PRODUCTION else "/openapi.json",
)
app.include_router(account.router)
app.include_router(members.router)
web.add_security_headers(app)


# ---------- Helpers ----------

def get_company_worker(session: Session, admin: User, worker_id: int) -> User:
    """A worker who has joined the admin's company at some point (they may have left or been removed since:
    their jobs stay with the company and can still be paid)."""
    worker = session.get(User, worker_id)
    row = membership(session, admin.company_id, worker_id) if worker is not None else None
    if worker is None or worker.role != Role.WORKER or row is None or row.joined_at is None:
        raise HTTPException(status_code=404, detail="Worker not found")
    return worker


def to_job_read(job: Job, details: list[JobDetail], worker_name: str, company_name: str) -> JobRead:
    return JobRead(
        **job.model_dump(),
        worker_name=worker_name,
        company_name=company_name,
        total=job.unit_price * job.quantity,
        details=[DetailIn(label=d.label, value=d.value) for d in details],
    )


def details_by_job(session: Session, job_ids: list[int]) -> dict[int, list[JobDetail]]:
    grouped: dict[int, list[JobDetail]] = {job_id: [] for job_id in job_ids}
    if job_ids:
        rows = session.exec(
            select(JobDetail).where(col(JobDetail.job_id).in_(job_ids)).order_by(JobDetail.position)
        ).all()
        for row in rows:
            grouped[row.job_id].append(row)
    return grouped


def company_name(session: Session, company_id: int) -> str:
    company = session.get(Company, company_id)
    return company.name if company is not None else ""


def check_username_free(session: Session, username: str) -> None:
    if find_user(session, username) is not None:
        raise HTTPException(status_code=409, detail="username_taken")


def save_details(session: Session, job: Job, details: list[DetailIn]) -> list[JobDetail]:
    rows = []
    for position, detail in enumerate(details):
        row = JobDetail(job_id=job.id, position=position, label=detail.label.strip(), value=detail.value.strip())
        session.add(row)
        rows.append(row)
    return rows


# ---------- Sign-in ----------

@app.post("/api/auth/register", response_model=LoginResult, status_code=201, dependencies=[Depends(limit_register)])
def register_company(data: CompanyCreate, session: SessionDep, background: BackgroundTasks):
    """Creates a company and its admin, and logs the admin in. An email address gets a confirmation link."""
    company_name_clean = clean_name(data.company_name)
    username = clean_name(data.username)
    if not company_name_clean or not username:
        raise HTTPException(status_code=422, detail="Company name and username are required")
    if find_company(session, company_name_clean) is not None:
        raise HTTPException(status_code=409, detail="company_taken")
    check_username_free(session, username)

    company = Company(name=company_name_clean, name_key=name_key(company_name_clean), created_at=now())
    session.add(company)
    session.flush()
    admin = User(
        company_id=company.id,
        username=username,
        username_key=name_key(username),
        role=Role.ADMIN,
        language=data.language,
        password_hash=hash_password(data.password),
        created_at=now(),
    )
    return finish_registration(session, admin, data.email, background)


@app.post("/api/auth/register-worker", response_model=LoginResult, status_code=201, dependencies=[Depends(limit_register)])
def register_worker(data: WorkerRegister, session: SessionDep, background: BackgroundTasks):
    """A worker signs up on their own; companies then invite them by username."""
    username = clean_name(data.username)
    if not username:
        raise HTTPException(status_code=422, detail="Username is required")
    check_username_free(session, username)
    worker = User(
        username=username,
        username_key=name_key(username),
        role=Role.WORKER,
        language=data.language,
        password_hash=hash_password(data.password),
        created_at=now(),
    )
    return finish_registration(session, worker, data.email, background)


def finish_registration(session: Session, user: User, email: str | None, background: BackgroundTasks) -> LoginResult:
    session.add(user)
    session.flush()
    email = clean_email(email)
    if email is not None:
        if not account.EMAIL_PATTERN.match(email):
            raise HTTPException(status_code=422, detail="Invalid email address")
        account.start_verification(session, user, email, background)
    token = issue_token(session, user)
    session.commit()
    return LoginResult(token=token, user=to_me(user))


@app.post("/api/auth/login", response_model=LoginResult, dependencies=[Depends(limit_login)])
def login(data: LoginIn, session: SessionDep):
    """One error for a wrong username or password, so the answer doesn't reveal which accounts exist."""
    user = find_user(session, data.username)

    if user is not None and user.password_hash is None:
        # An account from before passwords: the password given now becomes its password
        if len(data.password) < PASSWORD_MIN:
            raise HTTPException(status_code=400, detail="new_password_too_short")
        user.password_hash = hash_password(data.password)
        session.add(user)
    elif not verify_password(data.password, user.password_hash if user is not None else DUMMY_HASH) or user is None:
        raise HTTPException(status_code=401, detail="Wrong username or password")

    if not user.active:
        session.rollback()
        raise HTTPException(status_code=403, detail="This account has been switched off")
    token = issue_token(session, user)
    session.commit()
    return LoginResult(token=token, user=to_me(user))


@app.post("/api/auth/password", response_model=LoginResult, dependencies=[Depends(limit_password_change)])
def change_password(data: PasswordChange, user: CurrentUser, token: CurrentToken, session: SessionDep):
    """Sets or changes your own password. Your other sign-ins (other devices) are ended; this one gets a new token."""
    if user.password_hash is not None:
        if not data.current_password or not verify_password(data.current_password, user.password_hash):
            raise HTTPException(status_code=403, detail="wrong_current_password")
    user.password_hash = hash_password(data.new_password)
    session.add(user)
    end_other_sign_ins(session, user.id, keep=token)
    new_token = rotate_token(session, token)
    session.delete(token)
    session.commit()
    return LoginResult(token=new_token, user=to_me(user))


@app.get("/api/auth/me", response_model=Me)
def me(user: CurrentUser):
    return to_me(user)


@app.post("/api/auth/refresh", response_model=LoginResult)
def refresh(user: CurrentUser, token: CurrentToken, session: SessionDep):
    """Called on every app load: swaps the token for a new one, so a copied token stops working."""
    new_token = rotate_token(session, token)
    session.commit()
    return LoginResult(token=new_token, user=to_me(user))


@app.post("/api/auth/logout", status_code=204)
def logout(user: CurrentUser, token: CurrentToken, session: SessionDep):
    session.delete(token)
    session.commit()


# ---------- Jobs ----------

@app.get("/api/jobs", response_model=list[JobRead])
def list_jobs(user: CurrentUser, session: SessionDep):
    """A worker sees their own jobs (in every company); an admin sees every job of their company."""
    query = select(Job).order_by(Job.completion_date.desc(), Job.id.desc())
    if user.role == Role.WORKER:
        query = query.where(Job.worker_id == user.id)
    else:
        query = query.where(Job.company_id == user.company_id)
    jobs = session.exec(query).all()
    names = {u.id: u.username for u in session.exec(
        select(User).where(col(User.id).in_({job.worker_id for job in jobs}))
    ).all()}
    companies = {c.id: c.name for c in session.exec(
        select(Company).where(col(Company.id).in_({job.company_id for job in jobs}))
    ).all()}
    details = details_by_job(session, [job.id for job in jobs])
    return [
        to_job_read(job, details[job.id], names.get(job.worker_id, ""), companies.get(job.company_id, ""))
        for job in jobs
    ]


@app.post("/api/jobs", response_model=JobRead, status_code=201)
def create_job(data: JobCreate, worker: WorkerUser, session: SessionDep):
    """A new entry for one of the companies the worker currently works for."""
    if data.company_id is None or data.company_id not in active_company_ids(session, worker):
        raise HTTPException(status_code=403, detail="not_a_member")
    job = Job.model_validate({
        **data.model_dump(exclude={"details"}), "worker_id": worker.id, "created_at": now(),
    })
    session.add(job)
    session.flush()  # gives job an id
    details = save_details(session, job, data.details)
    emails.queue_job(session, job)
    session.commit()
    changes.bump(job.company_id)
    session.refresh(job)
    return to_job_read(job, details, worker.username, company_name(session, job.company_id))


@app.delete("/api/jobs/{job_id}", status_code=204)
def delete_job(job_id: int, worker: WorkerUser, session: SessionDep):
    job = session.get(Job, job_id)
    if job is None or job.worker_id != worker.id:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.payment_id is not None:
        raise HTTPException(status_code=409, detail="Paid jobs cannot be deleted")
    if job.company_id not in active_company_ids(session, worker):
        # Left or removed: the company keeps the entry as it is
        raise HTTPException(status_code=409, detail="not_member")
    for detail in session.exec(select(JobDetail).where(JobDetail.job_id == job_id)).all():
        session.delete(detail)
    emails.cancel_job(session, job_id)
    edits.stop(job_id)
    company_id = job.company_id
    session.delete(job)
    session.commit()
    changes.bump(company_id)


def get_own_unpaid_job(session: Session, worker: User, job_id: int) -> Job:
    job = session.get(Job, job_id)
    if job is None or job.worker_id != worker.id:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.payment_id is not None:
        raise HTTPException(status_code=409, detail="job_paid")
    if job.company_id not in active_company_ids(session, worker):
        # Left or removed: the company keeps the entry as it is
        raise HTTPException(status_code=409, detail="not_member")
    return job


@app.post("/api/jobs/{job_id}/editing", status_code=204)
def start_editing(job_id: int, worker: WorkerUser, session: SessionDep):
    """The edit form is open (sent when it opens and every few seconds after). While it lasts, the admin
    can't mark this worker as paid."""
    job = get_own_unpaid_job(session, worker, job_id)
    edits.start(job_id, worker.id, job.company_id)


@app.delete("/api/jobs/{job_id}/editing", status_code=204)
def stop_editing(job_id: int, worker: WorkerUser, session: SessionDep):
    job = session.get(Job, job_id)
    if job is not None and job.worker_id == worker.id:
        edits.stop(job_id)


@app.put("/api/jobs/{job_id}", response_model=JobRead)
def update_job(job_id: int, data: JobCreate, worker: WorkerUser, session: SessionDep):
    """Saves an edited entry. Only unpaid entries can be edited, and they stay with their company. No new email
    is sent: an email still waiting to go out is written at sending time, so it shows the edited entry."""
    job = get_own_unpaid_job(session, worker, job_id)
    for field, value in data.model_dump(exclude={"details", "company_id"}).items():
        setattr(job, field, value)
    job.revision += 1
    session.add(job)
    for old in session.exec(select(JobDetail).where(JobDetail.job_id == job_id)).all():
        session.delete(old)
    details = save_details(session, job, data.details)
    session.commit()
    edits.stop(job_id)
    changes.bump(job.company_id)
    session.refresh(job)
    return to_job_read(job, details, worker.username, company_name(session, job.company_id))


# ---------- Changes ----------

@app.get("/api/changes")
def get_changes(user: CurrentUser, session: SessionDep):
    """Open pages ask this every few seconds and reload their lists only when the version is different."""
    return {"version": changes.version(visible_company_ids(session, user), user.id)}


# ---------- Payments ----------

@app.get("/api/payments", response_model=list[PaymentRead])
def list_payments(user: CurrentUser, session: SessionDep):
    query = select(Payment).order_by(Payment.paid_at.desc(), Payment.id.desc())
    if user.role == Role.WORKER:
        query = query.where(Payment.worker_id == user.id)
    else:
        query = query.where(Payment.company_id == user.company_id)
    return session.exec(query).all()


@app.post("/api/payments", response_model=PaymentRead, status_code=201)
def mark_worker_paid(data: PaymentCreate, admin: AdminUser, session: SessionDep):
    """Marks every unpaid job a worker did for this company as paid."""
    worker = get_company_worker(session, admin, data.worker_id)
    unpaid = session.exec(
        select(Job).where(Job.worker_id == worker.id, Job.company_id == admin.company_id, col(Job.payment_id).is_(None))
    ).all()
    if not unpaid:
        raise HTTPException(status_code=409, detail="This worker has no unpaid jobs")
    # The admin saw different unpaid jobs (e.g. a new entry arrived, or one was edited, meanwhile): pay nothing,
    # so nobody pays for jobs they haven't seen
    if data.expected_count is not None and data.expected_count != len(unpaid):
        raise HTTPException(status_code=409, detail="unpaid_changed")
    if data.expected_jobs is not None and data.expected_jobs != {job.id: job.revision for job in unpaid}:
        raise HTTPException(status_code=409, detail="unpaid_changed")
    # An entry is open in an edit form: paying now could pay the old version
    if edits.worker_is_editing(worker.id, admin.company_id):
        raise HTTPException(status_code=409, detail="worker_editing")
    payment = Payment(worker_id=worker.id, company_id=admin.company_id, paid_at=now())
    session.add(payment)
    session.flush()  # gives payment an id
    for job in unpaid:
        job.payment_id = payment.id
        session.add(job)
    emails.queue_payment(session, payment)
    session.commit()
    changes.bump(admin.company_id)
    session.refresh(payment)
    return payment


@app.delete("/api/payments/{payment_id}", status_code=204)
def undo_payment(payment_id: int, admin: AdminUser, session: SessionDep):
    payment = session.get(Payment, payment_id)
    if payment is None or payment.company_id != admin.company_id:
        raise HTTPException(status_code=404, detail="Payment not found")
    for job in session.exec(select(Job).where(Job.payment_id == payment_id)).all():
        job.payment_id = None
        session.add(job)
    # Undone before the email went out: it's never sent
    emails.cancel_payment(session, payment_id)
    session.delete(payment)
    session.commit()
    changes.bump(admin.company_id)


# ---------- Quick prices (the current user's own) ----------

@app.get("/api/quick-prices", response_model=list[QuickPriceRead])
def list_quick_prices(user: CurrentUser, session: SessionDep):
    return session.exec(select(QuickPrice).where(QuickPrice.user_id == user.id).order_by(QuickPrice.id)).all()


@app.post("/api/quick-prices", response_model=QuickPriceRead)
def add_quick_price(data: QuickPriceCreate, user: CurrentUser, session: SessionDep):
    existing = session.exec(
        select(QuickPrice).where(
            QuickPrice.user_id == user.id,
            QuickPrice.amount == data.amount,
            QuickPrice.currency == data.currency,
        )
    ).first()
    if existing is not None:
        return existing
    price = QuickPrice.model_validate({**data.model_dump(), "user_id": user.id})
    session.add(price)
    session.commit()
    session.refresh(price)
    return price


@app.delete("/api/quick-prices/{price_id}", status_code=204)
def delete_quick_price(price_id: int, user: CurrentUser, session: SessionDep):
    price = session.get(QuickPrice, price_id)
    if price is None or price.user_id != user.id:
        raise HTTPException(status_code=404, detail="Quick price not found")
    session.delete(price)
    session.commit()


# ---------- Saved detail cards (the current user's own) ----------

@app.get("/api/saved-details", response_model=list[SavedDetailRead])
def list_saved_details(user: CurrentUser, session: SessionDep):
    return session.exec(select(SavedDetail).where(SavedDetail.user_id == user.id).order_by(SavedDetail.id)).all()


@app.post("/api/saved-details", response_model=SavedDetailRead)
def add_saved_detail(data: DetailIn, user: CurrentUser, session: SessionDep):
    label = data.label.strip()
    value = data.value.strip()
    existing = session.exec(
        select(SavedDetail).where(
            SavedDetail.user_id == user.id,
            SavedDetail.label == label,
            SavedDetail.value == value,
        )
    ).first()
    if existing is not None:
        return existing
    saved = SavedDetail(user_id=user.id, label=label, value=value)
    session.add(saved)
    session.commit()
    session.refresh(saved)
    return saved


@app.delete("/api/saved-details/{detail_id}", status_code=204)
def delete_saved_detail(detail_id: int, user: CurrentUser, session: SessionDep):
    saved = session.get(SavedDetail, detail_id)
    if saved is None or saved.user_id != user.id:
        raise HTTPException(status_code=404, detail="Saved detail not found")
    session.delete(saved)
    session.commit()


# Last, so every /api route above is matched first
web.serve_frontend(app)
