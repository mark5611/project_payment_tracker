# Settled: what does what

A file-by-file tour of the project, with the key code quoted. Line numbers refer to the code as of commit `771d12a`.

## Contents

1. [The big picture](#1-the-big-picture)
2. [Repository root](#2-repository-root)
3. [Backend](#3-backend-backend)
4. [Database migrations](#4-database-migrations-backendalembic)
5. [Frontend](#5-frontend-frontend)
6. [How the main flows work end to end](#6-how-the-main-flows-work-end-to-end)

---

## 1. The big picture

```
Browser (Vue 3 app)
   │  fetch('/api/...')  with  Authorization: Bearer <token>
   ▼
Cloudflare Tunnel  ──►  uvicorn on 127.0.0.1:8000  (one process)
                          │
                          ├── FastAPI routes      backend/app/main.py, account.py
                          ├── built frontend      backend/app/web.py serves frontend/dist
                          ├── email sender loop   backend/app/emails.py (every 30 s)
                          └── SQLite              backend/paymenttracker.db
```

- **Development:** Vite serves the frontend on `:5173` and forwards `/api` to the backend on `:8000`.
- **Production:** one server on `:8000` does everything: API, pages and emails.
- **Who uses it:**
  - **Workers** enter jobs and see their own jobs.
  - **Admins** see every job in their company, manage workers, and mark a worker's unpaid jobs as paid.
- **Kept in memory, so it works only with one server process:**
  - rate limits (`auth.py`)
  - change counters (`changes.py`)
  - the email loop (`emails.py`)

  This is why `start.sh` passes `--workers 1`.

---

## 2. Repository root

| File | What it does |
|---|---|
| `README.md` | Setup, running, production guide, email guide, security checklist |
| `start.sh` | Starts the app in production mode with one command |
| `.gitignore` | Keeps out `node_modules/`, `dist/`, `.venv/`, `__pycache__/`, `*.db`, `.env`, `HANDOFF.md` |
| `HANDOFF.md` | Local notes for picking up work in a new session. No longer in git. |

### `start.sh`

It stops if `backend/.env` is missing. Then it builds the frontend, prepares the backend and starts uvicorn:

```bash
(cd frontend && npm ci --no-audit --no-fund && npm run build)
...
.venv/bin/pip install --quiet -r requirements.txt
.venv/bin/alembic upgrade head
...
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-proxy-headers
```

- `--host 127.0.0.1`: only this machine can connect. Visitors come in through the tunnel.
- `--no-proxy-headers`: uvicorn ignores `X-Forwarded-For`. The real visitor IP comes from `CF-Connecting-IP` instead (see `client_ip` below).
- `--tunnel`: also starts a temporary `cloudflared` Quick Tunnel, which is stopped when the script exits (`trap ... EXIT`).

---

## 3. Backend (`backend/`)

| File | Role |
|---|---|
| `requirements.txt` | fastapi, uvicorn, sqlmodel, alembic (pinned versions) |
| `.env.example` | Template for `backend/.env`, the server's settings and secrets |
| `alembic.ini` | Alembic config (the database URL is overridden in `env.py`) |
| `app/__init__.py` | Loads `.env` before anything else |
| `app/settings.py` | Reads `.env` and sets `PRODUCTION` |
| `app/db.py` | SQLite engine and the per-request session |
| `app/models.py` | All tables and request/response shapes |
| `app/passwords.py` | scrypt hashing |
| `app/auth.py` | Tokens, current user, roles, rate limits |
| `app/main.py` | The FastAPI app and most routes |
| `app/account.py` | My account routes, email confirmation, unsubscribe |
| `app/changes.py` | Change counter per company, used for live updates |
| `app/emails.py` | Email texts, the outbox queue, digests and the sender loop |
| `app/mailer.py` | Actually sends mail with SMTP, or only logs it |
| `app/web.py` | Security headers, serving `frontend/dist` |

### `.env.example`

```ini
APP_ENV=production          # no /docs, HSTS header, backend serves the built pages
APP_URL=https://settled.com # used in email links
MAIL_MODE=log               # "log" = print emails only, "smtp" = really send
SMTP_HOST=smtp-relay.brevo.com
SMTP_PORT=587
SMTP_USERNAME=
SMTP_PASSWORD=
MAIL_FROM="Settled <noreply@settled.com>"
APP_TIMEZONE=Europe/Budapest
```

### `app/__init__.py`: load settings first

```python
# Load backend/.env before any module reads its settings
from . import settings  # noqa: F401
```

Python runs a package's `__init__.py` before any module inside it. So every `os.environ.get(...)` in other modules already sees the `.env` values.

### `app/settings.py`: a small `.env` reader

```python
ENV_FILE = Path(os.environ.get("SETTLED_ENV_FILE", Path(__file__).resolve().parent.parent / ".env"))
...
        os.environ.setdefault(key, value)
...
PRODUCTION = os.environ.get("APP_ENV", "development").lower() == "production"
```

- It uses `setdefault`, so a variable already set in the real environment wins over the file.
- Tests rely on this: `SETTLED_ENV_FILE=/nonexistent` skips the file completely.

### `app/db.py`: database connection

```python
DB_PATH = Path(os.environ.get("PAYMENTTRACKER_DB", Path(__file__).resolve().parent.parent / "paymenttracker.db"))
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})

def get_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session
```

- `PAYMENTTRACKER_DB` is how tests point at a copy of the database instead of the real one.
- `get_session` gives each request its own session through FastAPI's `Depends`.

### `app/models.py`: tables and data shapes

There are two kinds of classes in this file:
- `table=True` classes are database tables.
- The other classes describe request and response bodies. FastAPI checks incoming data against them.

**Tables:**

| Table | Holds |
|---|---|
| `Company` | `name`, plus `name_key` (lower-case and unique, so names match regardless of case) |
| `User` | Admin or worker of one company: `username_key` (unique within the company), `role`, `active`, `password_hash`, `email`, `language`, notification settings, `unsubscribe_key` |
| `AuthToken` | A sign-in: only the token's **SHA-256 hash**, plus `replaced_at` |
| `EmailVerification` | A new email address waiting for its confirmation link to be clicked |
| `OutboxEmail` | A notification waiting to be sent (payment, job, or digest) |
| `Job` | `task_name`, `completion_date`, `unit_price`, `currency`, `quantity`, `worker_id`, `payment_id` (empty = unpaid), `created_at` |
| `JobDetail` | Label and value pairs on a job, kept in order by `position` |
| `Payment` | One "mark as paid" action: `worker_id`, `paid_at` |
| `QuickPrice` | A worker's saved prices (amount and currency) |
| `SavedDetail` | A worker's reusable detail cards |

**Input limits.** The frontend uses the same numbers in `NewEntry.vue`:

```python
MAX_TASK_NAME = 200
MAX_QUANTITY = 1_000_000
MAX_DETAILS = 20
...
class JobBase(SQLModel):
    task_name: str = Field(min_length=1, max_length=MAX_TASK_NAME)
    completion_date: date
    unit_price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    currency: Currency = Field(max_length=3)
    quantity: int = Field(ge=1, le=MAX_QUANTITY)
```

**A payment is a group of jobs.** Paying sets `Job.payment_id` on every unpaid job of that worker. Undoing the payment clears it again.

```python
class Payment(SQLModel, table=True):
    """One 'mark as paid' action, covering every job the worker had unpaid at that moment."""
    id: int | None = Field(default=None, primary_key=True)
    worker_id: int = Field(foreign_key="user.id", index=True)
    paid_at: datetime

class PaymentCreate(SQLModel):
    worker_id: int
    # How many unpaid jobs the admin saw; if the server has a different number, nothing is paid
    expected_count: int | None = None
```

**`JobRead`** is what the API sends back for a job. `total` is calculated when the response is built and isn't stored:

```python
class JobRead(JobBase):
    id: int
    worker_id: int
    worker_name: str
    payment_id: int | None
    details: list[DetailIn]
    total: Decimal  # calculated, not stored
```

**`Me`** is the signed-in user's own account, as the frontend receives it. It includes `pending_email`, `notify_style`, `digest_hour` and `has_password`.

### `app/passwords.py`: password hashing

```python
N, R, P = 2 ** 15, 8, 1  # about 32 MB and ~0.1 s per hash

def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"scrypt${N}${R}${P}${salt.hex()}${_scrypt(password, salt, N, R, P).hex()}"

def verify_password(password: str, stored: str) -> bool:
    ...
    return hmac.compare_digest(actual, bytes.fromhex(expected))

# Checked when the user doesn't exist, so a wrong username takes as long as a wrong password
DUMMY_HASH = hash_password(secrets.token_urlsafe(16))
```

- The stored string includes its own settings (N, R, P), so the settings can be raised later without breaking old hashes.
- `compare_digest` compares in constant time, so the timing doesn't reveal how much of the hash matched.

### `app/auth.py`: sign-in, roles, rate limits

**Names.** Company names and usernames are matched without regard to case or extra spaces:

```python
def name_key(name: str) -> str:
    """Normalised form used for case-insensitive matching ('  Acme Kft ' -> 'acme kft')."""
    return " ".join(name.split()).casefold()
```

**Tokens.**
- A token is 32 random bytes. Only its hash is stored in the database.
- Every time the app loads, it swaps its token for a new one (rotation).
- An old token keeps working for 60 seconds, for other open tabs and requests already on their way.
- After that, using an old token means someone copied it. Every sign-in of that user is then ended.

```python
REPLACED_GRACE = timedelta(seconds=60)
REPLACED_KEPT_FOR = timedelta(days=180)

def find_token(session: Session, authorization: str | None) -> AuthToken:
    token = bearer_token(authorization)
    row = session.get(AuthToken, hash_token(token)) if token else None
    if row is None:
        raise HTTPException(status_code=401, detail="Not logged in")
    if row.replaced_at is not None and now() - as_utc(row.replaced_at) > REPLACED_GRACE:
        # Someone is using a token that was already swapped: the token was copied
        end_all_sign_ins(session, row.user_id)
        session.commit()
        raise HTTPException(status_code=401, detail="Not logged in")
    return row

def rotate_token(session: Session, row: AuthToken) -> str:
    if row.replaced_at is None:
        row.replaced_at = now()
        session.add(row)
    # Forget replaced tokens old enough that nobody could still hold them unnoticed
    session.exec(delete(AuthToken).where(...replaced_at < now() - REPLACED_KEPT_FOR))
    return issue_token(session, session.get(User, row.user_id))
```

**Dependencies.** These are chained, so a route only has to name what it needs:

```python
CurrentToken = Annotated[AuthToken, Depends(get_current_token)]
CurrentUser  = Annotated[User, Depends(get_current_user)]   # 401 if removed (active=False)
AdminUser    = Annotated[User, Depends(require_admin)]      # 403 unless admin
WorkerUser   = Annotated[User, Depends(require_worker)]     # 403 unless worker
```

For example, `def create_job(data: JobCreate, worker: WorkerUser, ...)` can only be called by a signed-in worker.

**The real visitor IP behind Cloudflare.** The `CF-Connecting-IP` header is trusted only when the request comes from this machine, which is where `cloudflared` runs:

```python
LOCAL_ADDRESSES = {"127.0.0.1", "::1"}

def client_ip(request: Request) -> str:
    peer = request.client.host if request.client else "unknown"
    if peer in LOCAL_ADDRESSES:
        forwarded = request.headers.get("cf-connecting-ip", "").strip()
        if forwarded:
            return forwarded[:64]
    return peer
```

**Rate limits.** Each limit is a sliding window per IP address, kept in memory:

```python
login_limiter = RateLimiter(limit=10, window=60)
register_limiter = RateLimiter(limit=5, window=60)
email_limiter = RateLimiter(limit=5, window=3600)       # per user: confirmation emails
link_limiter = RateLimiter(limit=20, window=60)          # verify / unsubscribe links
password_change_limiter = RateLimiter(limit=10, window=60)
```

When a limit is hit, the server answers `429` with a `Retry-After` header.

### `app/main.py`: the app and its routes

**Startup.**
- Creates the FastAPI app.
- Starts the email loop in the background. `EMAIL_SENDER=0` turns it off, which is what tests use.
- Hides `/docs` in production.
- Adds the account routes and the security headers.

```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    task = None
    if os.environ.get("EMAIL_SENDER", "1") != "0":
        task = asyncio.create_task(emails.run_forever())
    yield
    ...

app = FastAPI(
    title="Settled API",
    lifespan=lifespan,
    docs_url=None if PRODUCTION else "/docs",
    ...
)
app.include_router(account.router)
web.add_security_headers(app)
```

**All routes** (including the ones in `account.py`):

| Method and path | Who | What it does |
|---|---|---|
| `POST /api/auth/register` | anyone (5/min) | Creates a company and its admin, and signs the admin in |
| `POST /api/auth/login` | anyone (10/min) | Signs in with company, username and password |
| `POST /api/auth/password` | signed in | Changes your own password and signs out your other devices |
| `GET /api/auth/me` | signed in | Your account |
| `POST /api/auth/refresh` | signed in | Swaps your token for a new one (called on every app load) |
| `POST /api/auth/logout` | signed in | Deletes this token |
| `GET/POST /api/workers` | admin | Lists or adds workers |
| `PATCH /api/workers/{id}` | admin | Renames a worker |
| `POST /api/workers/{id}/password` | admin | Sets a worker's password and signs them out everywhere |
| `POST /api/workers/{id}/remove` / `restore` | admin | Turns a worker's access off or back on. Their jobs are kept. |
| `GET /api/jobs` | signed in | A worker gets their own jobs, an admin gets the whole company's |
| `POST /api/jobs` | worker | Creates a job with its details |
| `DELETE /api/jobs/{id}` | worker | Deletes your own unpaid job |
| `GET /api/changes` | signed in | `{version}` for live updates |
| `GET /api/payments` | signed in | Lists payments |
| `POST /api/payments` | admin | Marks all of a worker's unpaid jobs as paid |
| `DELETE /api/payments/{id}` | admin | Undoes a payment |
| `GET/POST/DELETE /api/quick-prices` | signed in | Your own quick prices |
| `GET/POST/DELETE /api/saved-details` | signed in | Your own detail cards |
| `PATCH /api/account` | signed in | Language and notification settings |
| `POST /api/account/email` (+`/resend`) | signed in | Starts an email address change, or removes the address |
| `POST /api/account/verify-email` | anyone (link) | Confirms an email address |
| `POST /api/unsubscribe` (+`/one-click`) | anyone (link) | Turns notifications off |

**Login.** The same error is returned for a wrong company, username or password. Even a username that doesn't exist gets checked against `DUMMY_HASH`, so the response takes just as long. Old accounts that don't have a password yet take the password typed now as their password:

```python
    if user is not None and user.password_hash is None:
        if len(data.password) < PASSWORD_MIN:
            raise HTTPException(status_code=400, detail="new_password_too_short")
        user.password_hash = hash_password(data.password)
        session.add(user)
    elif not verify_password(data.password, user.password_hash if user is not None else DUMMY_HASH) or user is None:
        raise HTTPException(status_code=401, detail="Wrong company name, username or password")
```

**Mark as paid.** This route protects against paying for jobs the admin hasn't seen:

```python
@app.post("/api/payments", response_model=PaymentRead, status_code=201)
def mark_worker_paid(data: PaymentCreate, admin: AdminUser, session: SessionDep):
    worker = get_company_worker(session, admin, data.worker_id)
    unpaid = session.exec(
        select(Job).where(Job.worker_id == worker.id, col(Job.payment_id).is_(None))
    ).all()
    if not unpaid:
        raise HTTPException(status_code=409, detail="This worker has no unpaid jobs")
    if data.expected_count is not None and data.expected_count != len(unpaid):
        raise HTTPException(status_code=409, detail="unpaid_changed")
    payment = Payment(worker_id=worker.id, paid_at=now())
    session.add(payment)
    session.flush()  # gives payment an id
    for job in unpaid:
        job.payment_id = payment.id
        session.add(job)
    emails.queue_payment(session, payment)
    session.commit()
    changes.bump(admin.company_id)
```

**The pattern every changing route follows:**
1. Make the change.
2. Queue or cancel emails.
3. `commit()`.
4. `changes.bump(company_id)`, so other people's open pages reload.

**Keeping companies apart.** Every query is limited to the caller's company:
- `get_company_worker` returns 404 for a worker from another company.
- `list_jobs` and `list_payments` filter by `company_user_ids`.

**The last line** of `main.py` adds the catch-all route that serves the frontend. It has to come after every `/api` route so those match first:

```python
# Last, so every /api route above is matched first
web.serve_frontend(app)
```

### `app/account.py`: My account, email links, unsubscribe

- A new email address is **not saved** to the account until its link is clicked. Until then it waits in `EmailVerification`.
- The link holds a random token. Only its hash is stored, and the link works for 24 hours.

```python
def start_verification(session: Session, user: User, email: str, background: BackgroundTasks) -> None:
    email_limiter.check_key(f"user:{user.id}")
    session.exec(delete(EmailVerification).where(EmailVerification.user_id == user.id))
    token = secrets.token_urlsafe(32)
    session.add(EmailVerification(token_hash=hash_token(token), user_id=user.id, email=email,
                                  expires_at=now() + emails.VERIFY_VALID_FOR))
    link = f"{mailer.APP_URL}/?verify={token}"
    background.add_task(mailer.send_quietly, emails.verification_mail(user, email, link))
```

- Notifications can only be turned on once the account has a confirmed email.
- Turning them on, or changing the digest style, resets `digest_covered_until`. That way the first summary starts from now instead of covering older entries.
- **Unsubscribe links** look like `?unsubscribe=<user_id>.<unsubscribe_key>`. The key is checked with `hmac.compare_digest`.
- `/api/unsubscribe/one-click` is the "Unsubscribe" button that mail apps show (from the `List-Unsubscribe-Post` header).

### `app/changes.py`: live update counter

```python
BOOT_ID = secrets.token_hex(4)
_counters: dict[int, int] = {}

def bump(company_id: int) -> None:
    with _lock:
        _counters[company_id] = _counters.get(company_id, 0) + 1

def version(company_id: int) -> str:
    with _lock:
        return f"{BOOT_ID}-{_counters.get(company_id, 0)}"
```

- Asking "has anything changed?" is very cheap: no database query.
- `BOOT_ID` changes on every restart, so open pages always reload once after the server comes back.

### `app/emails.py`: email notifications

**Who gets what:**
- **Workers:** "your jobs were marked as paid".
- **Admins:** one email per new entry (`each`), or a summary every hour (`hourly`) or once a day at a chosen hour (`daily`).
- Every email is written in the recipient's language. The texts are in the `TEXTS` dict (en, de, hu).

**Undo delay.** Emails wait 5 minutes before they go out. The email text is written at **sending** time, so an undone payment or a deleted job means nothing is sent:

```python
UNDO_DELAY = timedelta(minutes=5)

def queue_payment(session: Session, payment: Payment) -> None:
    worker = session.get(User, payment.worker_id)
    if wants_email(worker):
        session.add(OutboxEmail(user_id=worker.id, kind=EmailKind.PAYMENT, payment_id=payment.id,
                                send_after=now() + UNDO_DELAY, created_at=now()))

def cancel_payment(session: Session, payment_id: int) -> None:
    session.exec(delete(OutboxEmail).where(OutboxEmail.payment_id == payment_id))
```

**Summaries.**
- `last_boundary` works out the most recent time a summary was due, in `APP_TIMEZONE`.
- `schedule_digests` queues a summary covering `(digest_covered_until, boundary]` and moves `digest_covered_until` forward.

```python
def last_boundary(user: User, current: datetime) -> datetime:
    local = current.astimezone(TIME_ZONE)
    if user.notify_style == NotifyStyle.HOURLY:
        boundary = local.replace(minute=0, second=0, microsecond=0)
    else:
        boundary = local.replace(hour=user.digest_hour, minute=0, second=0, microsecond=0)
        if boundary > local:
            boundary -= timedelta(days=1)
            boundary = boundary.replace(hour=user.digest_hour)  # stays correct across clock changes
    return boundary.astimezone(UTC)
```

**The sending loop.** It runs every 30 seconds. A failed email is retried up to 5 times, waiting a little longer each time:

```python
def send_due(session: Session, current: datetime) -> int:
    rows = session.exec(
        select(OutboxEmail).where(OutboxEmail.send_after <= current, OutboxEmail.attempts < MAX_ATTEMPTS)
        .order_by(OutboxEmail.send_after)
    ).all()
    for row in rows:
        try:
            mail = build(session, row)
            if mail is not None:
                mailer.send(mail)
            session.delete(row)
        except Exception as e:
            row.attempts += 1
            row.last_error = str(e)[:500]
            row.send_after = current + timedelta(minutes=5 * row.attempts)
            session.add(row)
        session.commit()

async def run_forever() -> None:
    while True:
        try:
            await asyncio.to_thread(tick)
        except Exception:
            log.exception("Email round failed")
        await asyncio.sleep(CHECK_EVERY_SECONDS)
```

**Other details:**
- `format_amount` formats prices the same way the frontend does: `"4 120 Ft"`, `"24 132.12 €"`.
- `layout()` builds each email as both plain text and HTML. Every value is HTML-escaped.

### `app/mailer.py`: sending

```python
MAIL_MODE = os.environ.get("MAIL_MODE", "log")
...
def send(mail: Mail) -> None:
    """Raises on failure; the caller decides whether to retry."""
    message = build_message(mail)
    if MAIL_MODE != "smtp":
        sent_log.append(mail)
        del sent_log[:-50]
        log.info("Not sent (MAIL_MODE=log). To: %s | Subject: %s\n%s", mail.to, mail.subject, mail.text)
        return
    context = ssl.create_default_context()
    if SMTP_PORT == 465:
        with smtplib.SMTP_SSL(...) as smtp: ...
    else:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20) as smtp:
            smtp.starttls(context=context)
            smtp.login(SMTP_USERNAME, SMTP_PASSWORD)
            smtp.send_message(message)
```

- `build_message` adds the `List-Unsubscribe` and `List-Unsubscribe-Post` headers. They give mail apps their one-click unsubscribe button.
- `send_quietly` is used for confirmation emails. It logs a failure instead of raising it, so the API call still succeeds.

### `app/web.py`: headers and serving the frontend

**Security headers on every response:**

```python
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "font-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; "
    "frame-ancestors 'none'"
)
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}
```

- The CSP is skipped on `/docs` (that page loads scripts from a CDN).
- `Strict-Transport-Security` is added in production only.

**Serving the frontend.** This runs in production, or in development with `SERVE_FRONTEND=1`:

```python
    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str):
        if path == "api" or path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not Found")
        file = (FRONTEND_DIST / path).resolve()
        if path and file.is_file() and file.is_relative_to(FRONTEND_DIST):
            if path.startswith("assets/"):
                return FileResponse(file, headers={"Cache-Control": "public, max-age=31536000, immutable"})
            return FileResponse(file)
        if path.startswith("assets/"):
            raise HTTPException(status_code=404, detail="Not Found")
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
```

- `is_relative_to` blocks `../` paths that try to reach files outside `dist`.
- Files under `assets/` are cached for a year. Their names include a hash of their content, so a changed file always gets a new name.
- Any other path gets `index.html`, so `/?verify=...` links open the app.

---

## 4. Database migrations (`backend/alembic/`)

- `env.py` imports `app.models` (so Alembic knows the tables) and uses the same `DATABASE_URL` as the app. That means `PAYMENTTRACKER_DB` works for migrations too.
- `script.py.mako` is the template for new migration files.
- `README` is Alembic's default note.

```python
from app import models  # noqa: F401  (registers tables)
from app.db import DATABASE_URL
target_metadata = SQLModel.metadata
config.set_main_option("sqlalchemy.url", DATABASE_URL)
```

The migrations, in order (each one builds on the one before):

| # | File | Change |
|---|---|---|
| 1 | `b317d32dd911_create_job_and_quickprice_tables.py` | `job`, `quickprice` tables |
| 2 | `9c9c5c418b2c_add_payments.py` | `payment` table and `job.payment_id` |
| 3 | `dabe42768809_add_job_details_and_saved_details.py` | `jobdetail`, `saveddetail` |
| 4 | `1fef3282a761_companies_users_and_login.py` | `company`, `user`, tokens; jobs and prices linked to users |
| 5 | `be5b2cbe13a7_worker_active_flag.py` | `user.active` |
| 6 | `c41a7e2d9f10_hashed_rotating_tokens.py` | Tokens stored as hashes, plus `replaced_at` |
| 7 | `d8e3f1a6b2c4_user_passwords.py` | `user.password_hash` |
| 8 | `37e91ef5aa64_email_notifications.py` | `emailverification`, `outboxemail`, user email and notification columns, `job.created_at` |

`start.sh` runs `alembic upgrade head` on every start, so new migrations are applied automatically.

---

## 5. Frontend (`frontend/`)

| File | Role |
|---|---|
| `package.json` | Vue 3, vue-i18n, Bootstrap 5, Vite 8 |
| `vite.config.js` | Forwards `/api` to the backend during development |
| `index.html` | Page shell and CSP meta tag |
| `src/main.js` | Starts the app |
| `src/api.js` | Every backend call, plus token storage |
| `src/store.js` | Shared state, sign-in, loading, live updates, formatting |
| `src/i18n.js` | en/de/hu texts and the language setting |
| `src/theme.js` | Dark/light mode |
| `src/filter.js` | Filter rules for Completed Jobs |
| `src/styles/css.css` | Small style additions on top of Bootstrap |
| `src/App.vue` | The page frame: tabs, banners, which screen to show |
| `src/components/*.vue` | The screens and widgets (below) |

### `vite.config.js`

```js
server: {
    proxy: {
        // API_TARGET lets a test copy of the app talk to a test backend
        '/api': process.env.API_TARGET || 'http://127.0.0.1:8000',
    },
},
```

### `index.html`

- Starts in dark mode: `data-bs-theme="dark"`.
- Has a CSP `<meta>` tag with the same rules as the server header, except `frame-ancestors`, which only works as a real header.

### `src/main.js`

```js
createApp(App).use(i18n).mount('#app');
```

Importing `theme.js` sets the saved theme **before** the app first draws, so the page doesn't flash the wrong theme.

### `src/api.js`: talking to the backend

- The token lives in `localStorage.authToken`.
- It's read again on **every** request, because another tab may have rotated it since this tab loaded.

```js
export function getToken() {
    const stored = readToken();
    if (stored !== null) {
        token = stored;
    }
    return token;
}

async function request(method, url, body) {
    const options = { method, headers: {} };
    const token = getToken();
    if (token) {
        options.headers['Authorization'] = `Bearer ${token}`;
    }
    ...
    if (!res.ok) {
        ...
        if (res.status === 401 && token) {
            onUnauthorized();          // store.js signs the user out
        }
        throw new ApiError(method, url, res.status, detail);
    }
```

- `ApiError` carries `status` and `detail`. Components use them to pick a message, for example `409 unpaid_changed`.
- The `api` object has one method per route from the table in section 3.

### `src/store.js`: shared state and logic

**Shared lists**, used by every tab:

```js
export const jobs = ref([]);
export const quickPrices = ref([]);
export const payments = ref([]);
export const savedDetails = ref([]);
export const workers = ref([]); // admin only
export const currentUser = ref(null);
export const newEntryCount = ref(0);
```

**`run()`** wraps every user action. A failure becomes a friendly message, and `actionsRunning` pauses background updates while the action is in progress:

```js
export async function run(action, failMessage) {
    error.value = '';
    actionsRunning += 1;
    try {
        await action();
        return true;
    }
    catch (e) {
        console.error(e);
        error.value = failMessage;
        return false;
    }
    finally {
        actionsRunning -= 1;
    }
}
```

**Live updates.**
- Every 15 seconds while the tab is visible, and right away when you come back to the tab, the page asks for `/api/changes`.
- The lists are reloaded only if the version changed.
- For admins, it also counts the jobs it hadn't seen before. That's the "n new entries" note.

```js
export async function checkForChanges() {
    if (!currentUser.value || checking || actionsRunning > 0) {
        return;
    }
    checking = true;
    try {
        const { version } = await api.changes();
        if (version === lastVersion || !currentUser.value) {
            return;
        }
        const lists = await fetchSharedLists();
        if (actionsRunning > 0 || !currentUser.value) {
            return;
        }
        applySharedLists(lists, lastVersion !== null);
        lastVersion = version;
    }
    ...
}
```

**Sign-in.**
- On page load, `restoreLogin()` swaps the saved token for a new one with `api.refresh()`.
- `signedIn()` and `signedOut()` set up or clear everything.
- `syncLanguage()` copies the language shown on screen to the account, so emails come in the same language.

```js
export async function restoreLogin() {
    checkingLogin.value = true;
    try {
        if (getToken()) {
            const result = await api.refresh();
            setToken(result.token);
            currentUser.value = result.user;
            loadAll();
            startWatching();
            syncLanguage();
        }
    }
    ...
}
```

**Formatting.** It matches `emails.py`:

```js
// 300.00 -> "300", 300.15 -> "300.15", 4120 -> "4 120", 24132.12 -> "24 132.12"
export function formatAmount(amount) {
    const [whole, decimals] = Number(amount).toFixed(2).split('.');
    const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
    ...
}
```

`loadSetting` and `saveSetting` are safe wrappers around `localStorage`, for things like the last currency used.

### `src/i18n.js`: languages

- All texts for `en`, `de` and `hu` are in one `messages` object. **The keys must match in all three.**
- Plurals use the form `'{n} entry | {n} entries'` together with `t(key, count)`.

```js
export const LANGUAGES = [
    { code: 'en', label: 'English', dateLocale: 'en-GB' },
    { code: 'de', label: 'Deutsch', dateLocale: 'de-DE' },
    { code: 'hu', label: 'Magyar', dateLocale: 'hu-HU' },
];
export const i18n = createI18n({ legacy: false, locale: savedLanguage(), fallbackLocale: 'en', messages });
export function t(...args) { return i18n.global.t(...args); }   // for plain .js files
```

### `src/theme.js`

- Saves `'dark'` or `'light'` in `localStorage`. Dark is the default.
- Sets `data-bs-theme` on the `<html>` element, and Bootstrap switches its colours from that.

### `src/filter.js`: filtering Completed Jobs

- `emptyFilter()` gives a blank filter: worker, name, paid or unpaid, completion dates and payment dates.
- `jobMatches(job, payment, f)` checks one job against the filter.
- Dates are `YYYY-MM-DD` strings, so they can be compared as plain text.

```js
export function jobMatches(job, payment, f) {
    if (f.workerId !== '' && job.worker_id !== Number(f.workerId)) {
        return false;
    }
    const name = f.name.trim().toLowerCase();
    if (name && !job.task_name.toLowerCase().includes(name)) {
        return false;
    }
    ...
    if (f.paidFrom || f.paidTo) {
        if (!payment) {
            return false;
        }
        if (!inRange(localDate(payment.paid_at), f.paidFrom, f.paidTo)) {
            return false;
        }
    }
    return true;
}
```

### `src/App.vue`: the page frame

- Chooses what to show: a spinner while checking the sign-in, then `LoginPage`, or the signed-in app.
- Shows the tabs for the user's role:

```js
const TABS = [
    { id: 'entry', label: 'tabs.entry', roles: ['worker'] },
    { id: 'completed', label: 'tabs.completed', roles: ['worker', 'admin'] },
    { id: 'workers', label: 'tabs.workers', roles: ['admin'] },
];
const HOME_TAB = { worker: 'entry', admin: 'completed' };
```

- Shows the banners:
  - error and success messages
  - "set a password" for old accounts
  - the admin's "n new entries" note
- Shows a badge with the number of unpaid jobs on the Completed Jobs tab.
- Opens `AccountModal`.
- Switching tabs clears the messages.

### Components (`src/components/`)

| Component | Who sees it | What it does |
|---|---|---|
| `LoginPage.vue` | signed out | Login form and "create a company" form. Maps server errors to messages: 401 wrong login, 403 removed, 409 company name taken, 429 too many attempts, `new_password_too_short` |
| `NewEntry.vue` | worker | New job form: task, date, price (quick-price chips), currency, quantity, total shown as you type, up to 20 details, saved detail cards |
| `CompletedJobs.vue` | both | The job list. For admins, one section per worker. Unpaid jobs, payment groups that open and close, filter, details pop-up, mark paid, undo, delete |
| `JobFilter.vue` | both | The filter panel (`v-model` on the filter object), shows how many conditions are active |
| `JobDetailsModal.vue` | both | Pop-up with every field and detail of one job. Escape closes it, and the page behind doesn't scroll |
| `WorkersTab.vue` | admin | Add a worker, rename one or set their password, remove or restore, see each worker's unpaid total |
| `AccountModal.vue` | signed in | My account: email (with pending and resend), notifications, admin summary style and hour, password |
| `PasswordForm.vue` | signed in | Current, new and repeat password. Used inside `AccountModal` |
| `EmailLinkNotice.vue` | anyone | Handles `?verify=` and `?unsubscribe=` links from emails |
| `PreferencesBar.vue` | anyone | Language menu and theme switch (top right) |
| `ConfirmButton.vue` | — | Two-step "are you sure" button used for every destructive action |
| `RemoveIcon.vue` | — | The small × icon (a labelled SVG) |

**`NewEntry.vue`: saving a job.** Validation runs first. After saving, the details used become reusable cards, and the form clears but keeps the currency:

```js
function saveJob() {
    submitted.value = true;
    successMessage.value = '';
    if (Object.keys(fieldErrors.value).length > 0) {
        return;
    }
    saving.value = true;
    run(async () => {
        const job = await api.createJob({
            task_name: taskName.value.trim(),
            completion_date: completionDate.value,
            unit_price: setPrice.value.amount,
            currency: setPrice.value.currency,
            quantity: qty.value,
            details: filledDetails.value,
        });
        jobs.value.unshift(job);
        ...
        await saveDetailCards(job.details);
        ...
    }, t('entry.errSave'))
}
```

The price only counts once it's confirmed. `submitPrice()` sets `setPrice` and saves it as a quick price at the same time.

**`CompletedJobs.vue`: building the sections.**
- Active workers come first, then removed ones.
- While a filter is on, sections and payment groups with nothing matching are hidden.

```js
const sections = computed(() => {
    const owners = props.isAdmin
        ? [...workers.value].sort((a, b) => (b.active - a.active) || a.username.localeCompare(b.username))
        : [null];
    ...
        result.push({ key: worker ? worker.id : 'me', worker, allUnpaid, unpaid, batches });
    ...
});
```

**`CompletedJobs.vue`: mark paid.**
- It sends how many unpaid jobs the admin can see.
- On a 409, nothing was paid. The page reloads the lists and explains what happened.

```js
function markWorkerPaid(section) {
    const count = section.allUnpaid.length;
    const worker = section.worker;
    withBusy(() => {
        return run(async () => {
            let payment;
            try {
                payment = await api.markWorkerPaid(worker.id, count);
            }
            catch (e) {
                if (e.status === 409) {
                    await reloadSharedLists();
                    error.value = t('completed.unpaidChanged', { name: worker.username });
                    return;
                }
                throw e;
            }
            ...
```

**`ConfirmButton.vue`: the iPhone fix.**
- Safari doesn't focus a button when it's tapped.
- So pressing "Confirm" first blurs the button, the blur hid it, and the click that followed was lost.
- The `pressing` flag ignores that one blur:

```html
<button v-if="asking" class="btn btn-sm btn-danger text-nowrap"
        @pointerdown="pressing = true"
        @pointercancel="pressing = false"
        @click="confirm"
        @blur="onBlur"
        ref="confirmEl">
```

```js
const RESET_AFTER_MS = 4000;
// Moving away (clicking elsewhere, tabbing on) cancels; the blur from pressing the button itself doesn't
function onBlur() {
    if (!pressing.value) {
        reset();
    }
}
```

**`EmailLinkNotice.vue`: handling email links.** It removes the secret from the address bar straight away, then confirms the address or asks before unsubscribing:

```js
onMounted(() => {
    const params = new URLSearchParams(window.location.search);
    const verifyToken = params.get('verify');
    unsubscribeToken = params.get('unsubscribe') ?? '';
    if (!verifyToken && !unsubscribeToken) {
        return;
    }
    // Take the secret out of the address bar (and out of the browser history)
    window.history.replaceState(null, '', window.location.pathname);
    if (verifyToken) {
        verify(verifyToken);
    }
    else {
        state.value = 'askUnsubscribe';
    }
});
```

**`AccountModal.vue`.**
- Every change goes through `act()`. The server answers with the updated `Me`, which replaces `currentUser`.
- A 429 response shows "too many emails".

```js
async function act(action, success) {
    clearNotes();
    busy.value = true;
    try {
        currentUser.value = await action();
        ...
```

**`WorkersTab.vue`.**
- Rename and set a new password are both saved by the same Save button (two API calls).
- `replaceWorker()` also updates `worker_name` on that worker's jobs already on screen, so the new name shows up at once.

**`PreferencesBar.vue`.** Changing the language also saves it to the account with `syncLanguage()`, and clears messages that were written in the old language.

---

## 6. How the main flows work end to end

### Worker adds a job

1. `NewEntry.vue` → `api.createJob` → `POST /api/jobs`.
2. `create_job` saves the job and its `JobDetail` rows.
3. `emails.queue_job` queues one email per admin who wants an email for each entry, sent after 5 minutes.
4. The change is saved, and `changes.bump` runs.
5. Within 15 seconds, the admin's open page sees the new version, reloads its lists and shows "1 new entry".

### Admin marks a worker as paid

1. `CompletedJobs.vue` sends `expected_count`.
2. The server checks it against the real number of unpaid jobs:
   - **Different:** 409, nothing is paid, and the page reloads.
   - **The same:** a `Payment` is created, every unpaid job gets its `payment_id`, and a payment email for the worker is queued for 5 minutes later.
3. If the admin clicks **Undo** within 5 minutes, the payment is removed, the jobs become unpaid again, and the queued email is deleted.

### Signing in and staying signed in

1. Login → `issue_token` → the raw token goes to the browser and only its hash goes in the database.
2. Every page load → `POST /api/auth/refresh` → a new token, and the old one is marked `replaced_at`.
3. Someone uses an old token more than 60 seconds later → every sign-in of that user is ended.
4. Any 401 → `onUnauthorized` → `signedOut()` → the login page.

### Email address change

1. `AccountModal` → `POST /api/account/email` → an `EmailVerification` row, and the link is sent (or only logged when `MAIL_MODE=log`).
2. The user clicks `APP_URL/?verify=<token>` → `web.py` serves `index.html` → `EmailLinkNotice` → `POST /api/account/verify-email` → `user.email` is set.

### Production request path

Visitor → Cloudflare (HTTPS) → `cloudflared` on this machine → `127.0.0.1:8000` → security headers middleware → an `/api/...` route, or `frontend/dist`.
