import asyncio
import contextlib
import os
from contextlib import asynccontextmanager

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException
from sqlmodel import Session, col, select

from . import account, changes, edits, emails, web
from .settings import PRODUCTION

from .auth import (
    AdminUser,
    CurrentToken,
    CurrentUser,
    SessionDep,
    WorkerUser,
    clean_email,
    clean_name,
    find_company,
    end_all_sign_ins,
    end_other_sign_ins,
    issue_token,
    limit_login,
    limit_password_change,
    limit_register,
    name_key,
    now,
    rotate_token,
    to_me,
    to_user_read,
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
    PasswordSet,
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
    UserRead,
    WorkerCreate,
    WorkerUpdate,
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
web.add_security_headers(app)


# ---------- Helpers ----------

def company_user_ids(session: Session, company_id: int) -> dict[int, str]:
    """id -> username for everyone in the company."""
    users = session.exec(select(User).where(User.company_id == company_id)).all()
    return {u.id: u.username for u in users}


def username_taken(session: Session, company_id: int, username: str, except_id: int | None = None) -> bool:
    other = session.exec(
        select(User).where(User.company_id == company_id, User.username_key == name_key(username))
    ).first()
    return other is not None and other.id != except_id


def get_company_worker(session: Session, admin: User, worker_id: int) -> User:
    worker = session.get(User, worker_id)
    if worker is None or worker.company_id != admin.company_id or worker.role != Role.WORKER:
        raise HTTPException(status_code=404, detail="Worker not found")
    return worker


def to_job_read(job: Job, details: list[JobDetail], worker_name: str) -> JobRead:
    return JobRead(
        **job.model_dump(),
        worker_name=worker_name,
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


# ---------- Sign-in ----------

@app.post("/api/auth/register", response_model=LoginResult, status_code=201, dependencies=[Depends(limit_register)])
def register_company(data: CompanyCreate, session: SessionDep, background: BackgroundTasks):
    """Creates a company and its admin, and logs the admin in. An email address gets a confirmation link."""
    company_name = clean_name(data.company_name)
    username = clean_name(data.username)
    if not company_name or not username:
        raise HTTPException(status_code=422, detail="Company name and username are required")
    if find_company(session, company_name) is not None:
        raise HTTPException(status_code=409, detail="A company with this name already exists")

    company = Company(name=company_name, name_key=name_key(company_name), created_at=now())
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
    session.add(admin)
    session.flush()
    email = clean_email(data.email)
    if email is not None:
        if not account.EMAIL_PATTERN.match(email):
            raise HTTPException(status_code=422, detail="Invalid email address")
        account.start_verification(session, admin, email, background)
    token = issue_token(session, admin)
    session.commit()
    return LoginResult(token=token, user=to_me(admin, company))


@app.post("/api/auth/login", response_model=LoginResult, dependencies=[Depends(limit_login)])
def login(data: LoginIn, session: SessionDep):
    """One error for a wrong company, username or password, so the answer doesn't reveal which accounts exist."""
    company = find_company(session, data.company_name)
    user = None
    if company is not None:
        user = session.exec(
            select(User).where(User.company_id == company.id, User.username_key == name_key(data.username))
        ).first()

    if user is not None and user.password_hash is None:
        # An account from before passwords: the password given now becomes its password
        if len(data.password) < PASSWORD_MIN:
            raise HTTPException(status_code=400, detail="new_password_too_short")
        user.password_hash = hash_password(data.password)
        session.add(user)
    elif not verify_password(data.password, user.password_hash if user is not None else DUMMY_HASH) or user is None:
        raise HTTPException(status_code=401, detail="Wrong company name, username or password")

    if not user.active:
        session.rollback()
        raise HTTPException(status_code=403, detail="This user has been removed by the company admin")
    token = issue_token(session, user)
    session.commit()
    return LoginResult(token=token, user=to_me(user, company))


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
    return LoginResult(token=new_token, user=to_me(user, session.get(Company, user.company_id)))


@app.get("/api/auth/me", response_model=Me)
def me(user: CurrentUser, session: SessionDep):
    return to_me(user, session.get(Company, user.company_id))


@app.post("/api/auth/refresh", response_model=LoginResult)
def refresh(user: CurrentUser, token: CurrentToken, session: SessionDep):
    """Called on every app load: swaps the token for a new one, so a copied token stops working."""
    new_token = rotate_token(session, token)
    session.commit()
    return LoginResult(token=new_token, user=to_me(user, session.get(Company, user.company_id)))


@app.post("/api/auth/logout", status_code=204)
def logout(user: CurrentUser, token: CurrentToken, session: SessionDep):
    session.delete(token)
    session.commit()


# ---------- Workers (admin) ----------

@app.get("/api/workers", response_model=list[UserRead])
def list_workers(admin: AdminUser, session: SessionDep):
    workers = session.exec(
        select(User)
        .where(User.company_id == admin.company_id, User.role == Role.WORKER)
        .order_by(User.username_key)
    ).all()
    return [to_user_read(worker) for worker in workers]


@app.post("/api/workers", response_model=UserRead, status_code=201)
def create_worker(data: WorkerCreate, admin: AdminUser, session: SessionDep):
    username = clean_name(data.username)
    if not username:
        raise HTTPException(status_code=422, detail="Username is required")
    if username_taken(session, admin.company_id, username):
        raise HTTPException(status_code=409, detail="This username is already used in your company")
    worker = User(
        company_id=admin.company_id,
        username=username,
        username_key=name_key(username),
        role=Role.WORKER,
        password_hash=hash_password(data.password),
        created_at=now(),
    )
    session.add(worker)
    session.commit()
    changes.bump(admin.company_id)
    session.refresh(worker)
    return to_user_read(worker)


@app.patch("/api/workers/{worker_id}", response_model=UserRead)
def update_worker(worker_id: int, data: WorkerUpdate, admin: AdminUser, session: SessionDep):
    """Renames a worker. Their jobs show the new name. (Workers manage their own email address.)"""
    worker = get_company_worker(session, admin, worker_id)
    username = clean_name(data.username)
    if not username:
        raise HTTPException(status_code=422, detail="Username is required")
    if username_taken(session, admin.company_id, username, except_id=worker.id):
        raise HTTPException(status_code=409, detail="This username is already used in your company")
    worker.username = username
    worker.username_key = name_key(username)
    session.add(worker)
    session.commit()
    changes.bump(admin.company_id)
    session.refresh(worker)
    return to_user_read(worker)


@app.post("/api/workers/{worker_id}/password", response_model=UserRead)
def set_worker_password(worker_id: int, data: PasswordSet, admin: AdminUser, session: SessionDep):
    """Sets a new password for a worker (e.g. they forgot it). They are logged out everywhere."""
    worker = get_company_worker(session, admin, worker_id)
    worker.password_hash = hash_password(data.password)
    session.add(worker)
    end_all_sign_ins(session, worker.id)
    session.commit()
    changes.bump(admin.company_id)
    session.refresh(worker)
    return to_user_read(worker)


@app.post("/api/workers/{worker_id}/remove", response_model=UserRead)
def remove_worker(worker_id: int, admin: AdminUser, session: SessionDep):
    """Removes a worker's access: they are logged out and can't log in. Their jobs and payments are kept."""
    worker = get_company_worker(session, admin, worker_id)
    worker.active = False
    session.add(worker)
    end_all_sign_ins(session, worker.id)
    session.commit()
    changes.bump(admin.company_id)
    session.refresh(worker)
    return to_user_read(worker)


@app.post("/api/workers/{worker_id}/restore", response_model=UserRead)
def restore_worker(worker_id: int, admin: AdminUser, session: SessionDep):
    worker = get_company_worker(session, admin, worker_id)
    worker.active = True
    session.add(worker)
    session.commit()
    changes.bump(admin.company_id)
    session.refresh(worker)
    return to_user_read(worker)


# ---------- Jobs ----------

@app.get("/api/jobs", response_model=list[JobRead])
def list_jobs(user: CurrentUser, session: SessionDep):
    """A worker sees their own jobs; an admin sees every job in the company."""
    names = company_user_ids(session, user.company_id)
    query = select(Job).order_by(Job.completion_date.desc(), Job.id.desc())
    if user.role == Role.WORKER:
        query = query.where(Job.worker_id == user.id)
    else:
        query = query.where(col(Job.worker_id).in_(list(names)))
    jobs = session.exec(query).all()
    details = details_by_job(session, [job.id for job in jobs])
    return [to_job_read(job, details[job.id], names.get(job.worker_id, "")) for job in jobs]


@app.post("/api/jobs", response_model=JobRead, status_code=201)
def create_job(data: JobCreate, worker: WorkerUser, session: SessionDep):
    job = Job.model_validate({**data.model_dump(exclude={"details"}), "worker_id": worker.id, "created_at": now()})
    session.add(job)
    session.flush()  # gives job an id
    details = []
    for position, detail in enumerate(data.details):
        row = JobDetail(job_id=job.id, position=position, label=detail.label.strip(), value=detail.value.strip())
        session.add(row)
        details.append(row)
    emails.queue_job(session, job, worker.company_id)
    session.commit()
    changes.bump(worker.company_id)
    session.refresh(job)
    return to_job_read(job, details, worker.username)


@app.delete("/api/jobs/{job_id}", status_code=204)
def delete_job(job_id: int, worker: WorkerUser, session: SessionDep):
    job = session.get(Job, job_id)
    if job is None or job.worker_id != worker.id:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.payment_id is not None:
        raise HTTPException(status_code=409, detail="Paid jobs cannot be deleted")
    for detail in session.exec(select(JobDetail).where(JobDetail.job_id == job_id)).all():
        session.delete(detail)
    emails.cancel_job(session, job_id)
    edits.stop(job_id)
    session.delete(job)
    session.commit()
    changes.bump(worker.company_id)


def get_own_unpaid_job(session: Session, worker: User, job_id: int) -> Job:
    job = session.get(Job, job_id)
    if job is None or job.worker_id != worker.id:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.payment_id is not None:
        raise HTTPException(status_code=409, detail="job_paid")
    return job


@app.post("/api/jobs/{job_id}/editing", status_code=204)
def start_editing(job_id: int, worker: WorkerUser, session: SessionDep):
    """The edit form is open (sent when it opens and every few seconds after). While it lasts, the admin
    can't mark this worker as paid."""
    get_own_unpaid_job(session, worker, job_id)
    edits.start(job_id, worker.id)


@app.delete("/api/jobs/{job_id}/editing", status_code=204)
def stop_editing(job_id: int, worker: WorkerUser, session: SessionDep):
    job = session.get(Job, job_id)
    if job is not None and job.worker_id == worker.id:
        edits.stop(job_id)


@app.put("/api/jobs/{job_id}", response_model=JobRead)
def update_job(job_id: int, data: JobCreate, worker: WorkerUser, session: SessionDep):
    """Saves an edited entry. Only unpaid entries can be edited. No new email is sent: an email still
    waiting to go out is written at sending time, so it shows the edited entry."""
    job = get_own_unpaid_job(session, worker, job_id)
    for field, value in data.model_dump(exclude={"details"}).items():
        setattr(job, field, value)
    job.revision += 1
    session.add(job)
    for old in session.exec(select(JobDetail).where(JobDetail.job_id == job_id)).all():
        session.delete(old)
    details = []
    for position, detail in enumerate(data.details):
        row = JobDetail(job_id=job.id, position=position, label=detail.label.strip(), value=detail.value.strip())
        session.add(row)
        details.append(row)
    session.commit()
    edits.stop(job_id)
    changes.bump(worker.company_id)
    session.refresh(job)
    return to_job_read(job, details, worker.username)


# ---------- Changes ----------

@app.get("/api/changes")
def get_changes(user: CurrentUser):
    """Open pages ask this every few seconds and reload their lists only when the version is different."""
    return {"version": changes.version(user.company_id)}


# ---------- Payments ----------

@app.get("/api/payments", response_model=list[PaymentRead])
def list_payments(user: CurrentUser, session: SessionDep):
    query = select(Payment).order_by(Payment.paid_at.desc(), Payment.id.desc())
    if user.role == Role.WORKER:
        query = query.where(Payment.worker_id == user.id)
    else:
        query = query.where(col(Payment.worker_id).in_(list(company_user_ids(session, user.company_id))))
    return session.exec(query).all()


@app.post("/api/payments", response_model=PaymentRead, status_code=201)
def mark_worker_paid(data: PaymentCreate, admin: AdminUser, session: SessionDep):
    """Marks every unpaid job of one worker as paid."""
    worker = get_company_worker(session, admin, data.worker_id)
    unpaid = session.exec(
        select(Job).where(Job.worker_id == worker.id, col(Job.payment_id).is_(None))
    ).all()
    if not unpaid:
        raise HTTPException(status_code=409, detail="This worker has no unpaid jobs")
    # The admin saw a different number of unpaid jobs (e.g. a new entry arrived meanwhile): pay nothing,
    # so nobody pays for jobs they haven't seen
    if data.expected_count is not None and data.expected_count != len(unpaid):
        raise HTTPException(status_code=409, detail="unpaid_changed")
    if data.expected_jobs is not None and data.expected_jobs != {job.id: job.revision for job in unpaid}:
        raise HTTPException(status_code=409, detail="unpaid_changed")
    # An entry is open in an edit form: paying now could pay the old version
    if edits.worker_is_editing(worker.id):
        raise HTTPException(status_code=409, detail="worker_editing")
    payment = Payment(worker_id=worker.id, paid_at=now())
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
    if payment is None:
        raise HTTPException(status_code=404, detail="Payment not found")
    get_company_worker(session, admin, payment.worker_id)  # 404 if it's another company's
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
