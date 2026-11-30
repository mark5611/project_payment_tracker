"""Sign-in without passwords: a company name + username pair identifies a user.

Known limitation (agreed for now): anyone who knows a company name and a username can log in.
The token returned at login never expires; logging out deletes it.
"""
import secrets
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, Header, HTTPException
from sqlmodel import Session, select

from .db import get_session
from .models import AuthToken, Company, Me, Role, User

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


def issue_token(session: Session, user: User) -> str:
    token = secrets.token_urlsafe(32)
    session.add(AuthToken(token=token, user_id=user.id, created_at=now()))
    return token


def to_me(user: User, company: Company) -> Me:
    return Me(
        id=user.id,
        username=user.username,
        email=user.email,
        role=user.role,
        active=user.active,
        company_id=company.id,
        company_name=company.name,
    )


def get_current_user(session: SessionDep, authorization: Annotated[str | None, Header()] = None) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not logged in")
    token = session.get(AuthToken, authorization.removeprefix("Bearer ").strip())
    if token is None:
        raise HTTPException(status_code=401, detail="Not logged in")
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
