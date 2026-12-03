"""Sign-in with username + password (usernames are unique across the app) (passwords are hashed, see passwords.py).

Tokens:
- Only a SHA-256 hash is stored in the database.
- They don't expire, but the app swaps its token for a new one on every load (POST /api/auth/refresh).
- A replaced token keeps working for a short grace period (other open tabs, requests in flight).
- A replaced token used after that is treated as stolen: every sign-in of that user is ended.
- Logging out deletes the token.
"""
import hashlib
import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request
from sqlmodel import Session, delete, select

from .db import get_session
from sqlalchemy.orm import object_session

from .models import AuthToken, Company, EmailVerification, Me, Membership, MembershipStatus, Role, User, UserRead

SessionDep = Annotated[Session, Depends(get_session)]


def name_key(name: str) -> str:
    """Normalised form used for case-insensitive matching ('  Acme Kft ' -> 'acme kft')."""
    return " ".join(name.split()).casefold()


def clean_name(name: str) -> str:
    """Display form: trimmed, inner whitespace collapsed."""
    return " ".join(name.split())


def clean_email(email: str | None) -> str | None:
    if email is None:
        return None
    email = email.strip()
    return email or None


def now() -> datetime:
    return datetime.now(UTC)


# How long a replaced token still works
REPLACED_GRACE = timedelta(seconds=60)
# How long replaced tokens are remembered for spotting stolen copies
REPLACED_KEPT_FOR = timedelta(days=180)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue_token(session: Session, user: User) -> str:
    token = secrets.token_urlsafe(32)
    session.add(AuthToken(token_hash=hash_token(token), user_id=user.id, created_at=now()))
    return token


def as_utc(value: datetime) -> datetime:
    # SQLite gives datetimes back without a time zone; they were stored as UTC
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def end_all_sign_ins(session: Session, user_id: int) -> None:
    session.exec(delete(AuthToken).where(AuthToken.user_id == user_id))


def bearer_token(authorization: str | None) -> str | None:
    if not authorization or not authorization.startswith("Bearer "):
        return None
    return authorization.removeprefix("Bearer ").strip() or None


def find_token(session: Session, authorization: str | None) -> AuthToken:
    """The stored sign-in for this request, or 401. Reuse of an old replaced token ends all the user's sign-ins."""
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
    """Retires this token and returns a new one for the same user."""
    if row.replaced_at is None:
        row.replaced_at = now()
        session.add(row)
    # Forget replaced tokens old enough that nobody could still hold them unnoticed
    session.exec(delete(AuthToken).where(
        AuthToken.user_id == row.user_id,
        AuthToken.replaced_at.is_not(None),
        AuthToken.replaced_at < now() - REPLACED_KEPT_FOR,
    ))
    return issue_token(session, session.get(User, row.user_id))


def pending_email(user: User) -> str | None:
    session = object_session(user)
    if session is None:
        return None
    row = session.exec(
        select(EmailVerification)
        .where(EmailVerification.user_id == user.id, EmailVerification.expires_at > now())
        .order_by(EmailVerification.expires_at.desc())
    ).first()
    return row.email if row is not None else None


def to_me(user: User, company: Company | None = None) -> Me:
    """The signed-in account. Admins get their company; workers see theirs on the Companies tab."""
    if company is None and user.company_id is not None:
        session = object_session(user)
        company = session.get(Company, user.company_id) if session is not None else None
    return Me(
        id=user.id,
        username=user.username,
        email=user.email,
        role=user.role,
        active=user.active,
        has_password=user.password_hash is not None,
        company_id=company.id if company is not None else None,
        company_name=company.name if company is not None else None,
        language=user.language,
        notify=user.notify,
        notify_style=user.notify_style,
        digest_hour=user.digest_hour,
        pending_email=pending_email(user),
    )


def to_user_read(user: User) -> UserRead:
    return UserRead(
        id=user.id,
        username=user.username,
        email=user.email,
        role=user.role,
        active=user.active,
        has_password=user.password_hash is not None,
    )


def end_other_sign_ins(session: Session, user_id: int, keep: AuthToken) -> None:
    session.exec(delete(AuthToken).where(AuthToken.user_id == user_id, AuthToken.token_hash != keep.token_hash))


def get_current_token(session: SessionDep, authorization: Annotated[str | None, Header()] = None) -> AuthToken:
    return find_token(session, authorization)


CurrentToken = Annotated[AuthToken, Depends(get_current_token)]


def get_current_user(session: SessionDep, token: CurrentToken) -> User:
    user = session.get(User, token.user_id)
    if user is None or not user.active:
        raise HTTPException(status_code=401, detail="Not logged in")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> User:
    if user.role != Role.ADMIN:
        raise HTTPException(status_code=403, detail="Only an admin can do this")
    return user


def require_worker(user: CurrentUser) -> User:
    if user.role != Role.WORKER:
        raise HTTPException(status_code=403, detail="Only a worker can do this")
    return user


AdminUser = Annotated[User, Depends(require_admin)]
WorkerUser = Annotated[User, Depends(require_worker)]


def find_company(session: Session, company_name: str) -> Company | None:
    return session.exec(select(Company).where(Company.name_key == name_key(company_name))).first()


def find_user(session: Session, username: str) -> User | None:
    return session.exec(select(User).where(User.username_key == name_key(username))).first()


def membership(session: Session, company_id: int, user_id: int) -> Membership | None:
    return session.exec(
        select(Membership).where(Membership.company_id == company_id, Membership.user_id == user_id)
    ).first()


def active_company_ids(session: Session, user: User) -> list[int]:
    """Companies a worker can make entries for."""
    return list(session.exec(
        select(Membership.company_id).where(Membership.user_id == user.id, Membership.status == MembershipStatus.ACTIVE)
    ).all())


def visible_company_ids(session: Session, user: User) -> list[int]:
    """Companies whose data this user sees: an admin's own; for a worker, every company they ever joined
    (after leaving they still see their own past jobs there)."""
    if user.role == Role.ADMIN:
        return [user.company_id] if user.company_id is not None else []
    return list(session.exec(
        select(Membership.company_id).where(Membership.user_id == user.id, Membership.joined_at.is_not(None))
    ).all())


# ---------- Rate limiting for login and company creation ----------

LOCAL_ADDRESSES = {"127.0.0.1", "::1"}


def client_ip(request: Request) -> str:
    """The visitor's address. Behind Cloudflare Tunnel every request arrives from cloudflared on this machine,
    so the real address is taken from Cloudflare's CF-Connecting-IP header. The header is trusted only on
    requests from this machine: anyone else could just make it up."""
    peer = request.client.host if request.client else "unknown"
    if peer in LOCAL_ADDRESSES:
        forwarded = request.headers.get("cf-connecting-ip", "").strip()
        if forwarded:
            return forwarded[:64]
    return peer


class RateLimiter:
    """Allows `limit` requests per `window` seconds from one address. Kept in memory: resets on restart."""

    def __init__(self, limit: int, window: float):
        self.limit = limit
        self.window = window
        self.hits: dict[str, deque] = defaultdict(deque)
        self.lock = threading.Lock()

    def check(self, request: Request) -> None:
        self.check_key(client_ip(request))

    def check_key(self, key: str) -> None:
        current = time.monotonic()
        with self.lock:
            hits = self.hits[key]
            while hits and current - hits[0] > self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                retry_after = int(self.window - (current - hits[0])) + 1
                raise HTTPException(
                    status_code=429,
                    detail="Too many attempts, please wait a minute",
                    headers={"Retry-After": str(retry_after)},
                )
            hits.append(current)
            # Drop addresses that have gone quiet so the table doesn't grow forever
            if len(self.hits) > 10_000:
                for other in [k for k, v in self.hits.items() if not v or current - v[-1] > self.window]:
                    del self.hits[other]


login_limiter = RateLimiter(limit=10, window=60)
register_limiter = RateLimiter(limit=5, window=60)
# Confirmation emails: per user, so nobody can use the app to flood an inbox
email_limiter = RateLimiter(limit=5, window=3600)
# Confirmation and unsubscribe links: per address, against guessing
link_limiter = RateLimiter(limit=20, window=60)
# Changing your password checks the current one, so it gets a limit too
password_change_limiter = RateLimiter(limit=10, window=60)
# "Forgot password" emails, per address
forgot_limiter = RateLimiter(limit=5, window=600)
# Username search while inviting (one request per typed letter)
search_limiter = RateLimiter(limit=120, window=60)


def limit_login(request: Request) -> None:
    login_limiter.check(request)


def limit_password_change(request: Request) -> None:
    password_change_limiter.check(request)


def limit_register(request: Request) -> None:
    register_limiter.check(request)


def limit_links(request: Request) -> None:
    link_limiter.check(request)


def limit_forgot(request: Request) -> None:
    forgot_limiter.check(request)


def limit_search(request: Request) -> None:
    search_limiter.check(request)
