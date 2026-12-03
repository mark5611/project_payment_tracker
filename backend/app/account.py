"""Your own account: language, email address (confirmed by a link) and email notifications. Also unsubscribing."""
import hmac
import re
import secrets

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlmodel import Session, delete, select

from . import emails, mailer
from .auth import (
    CurrentUser,
    SessionDep,
    as_utc,
    clean_email,
    email_limiter,
    end_all_sign_ins,
    find_user,
    hash_token,
    issue_token,
    limit_forgot,
    limit_links,
    now,
    to_me,
)
from .models import (
    AccountUpdate,
    EmailChange,
    EmailVerification,
    ForgotIn,
    LoginResult,
    Me,
    PasswordReset,
    ResetIn,
    Role,
    TokenIn,
    User,
)
from .passwords import hash_password

router = APIRouter()

EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def me_of(session: Session, user: User) -> Me:
    return to_me(user)


def start_verification(session: Session, user: User, email: str, background: BackgroundTasks) -> None:
    """Replaces any earlier pending address and sends a confirmation link to the new one."""
    email_limiter.check_key(f"user:{user.id}")
    session.exec(delete(EmailVerification).where(EmailVerification.user_id == user.id))
    token = secrets.token_urlsafe(32)
    session.add(EmailVerification(token_hash=hash_token(token), user_id=user.id, email=email,
                                  expires_at=now() + emails.VERIFY_VALID_FOR))
    link = f"{mailer.APP_URL}/?verify={token}"
    # Built now (the user's language and name), sent after the response
    background.add_task(mailer.send_quietly, emails.verification_mail(user, email, link))


@router.patch("/api/account", response_model=Me)
def update_account(data: AccountUpdate, user: CurrentUser, session: SessionDep):
    if data.language is not None:
        user.language = data.language
    if data.notify is not None:
        if data.notify and not user.email:
            raise HTTPException(status_code=409, detail="Confirm an email address first")
        if data.notify and not user.notify:
            # Summaries start from now, not from old entries
            user.digest_covered_until = None
        user.notify = data.notify
    if user.role == Role.ADMIN:
        if data.notify_style is not None and data.notify_style != user.notify_style:
            user.notify_style = data.notify_style
            user.digest_covered_until = None
        if data.digest_hour is not None:
            user.digest_hour = data.digest_hour
    session.add(user)
    session.commit()
    session.refresh(user)
    return me_of(session, user)


@router.post("/api/account/email", response_model=Me)
def change_email(data: EmailChange, user: CurrentUser, session: SessionDep, background: BackgroundTasks):
    """A new address only replaces the current one once its confirmation link is clicked. Empty = remove it."""
    email = clean_email(data.email)
    if email is None:
        user.email = None
        user.notify = False
        session.exec(delete(EmailVerification).where(EmailVerification.user_id == user.id))
    elif email.casefold() == (user.email or "").casefold():
        # Back to the current address: drop the pending change
        session.exec(delete(EmailVerification).where(EmailVerification.user_id == user.id))
    else:
        if not EMAIL_PATTERN.match(email):
            raise HTTPException(status_code=422, detail="Invalid email address")
        start_verification(session, user, email, background)
    session.add(user)
    session.commit()
    session.refresh(user)
    return me_of(session, user)


@router.post("/api/account/email/resend", response_model=Me)
def resend_verification(user: CurrentUser, session: SessionDep, background: BackgroundTasks):
    pending = session.exec(select(EmailVerification).where(EmailVerification.user_id == user.id)).first()
    if pending is None:
        raise HTTPException(status_code=404, detail="No email address is waiting to be confirmed")
    start_verification(session, user, pending.email, background)
    session.commit()
    return me_of(session, user)


@router.post("/api/account/verify-email", dependencies=[Depends(limit_links)])
def verify_email(data: TokenIn, session: SessionDep):
    """Opened from the link in the confirmation email; works without being logged in."""
    row = session.get(EmailVerification, hash_token(data.token))
    if row is None or as_utc(row.expires_at) < now():
        raise HTTPException(status_code=400, detail="invalid_or_expired")
    user = session.get(User, row.user_id)
    user.email = row.email
    session.add(user)
    session.exec(delete(EmailVerification).where(EmailVerification.user_id == user.id))
    session.commit()
    return {"email": user.email}


def unsubscribe_user(session: Session, token: str) -> User:
    user_id, _, key = token.partition(".")
    user = session.get(User, int(user_id)) if user_id.isdigit() else None
    if user is None or not user.unsubscribe_key or not hmac.compare_digest(user.unsubscribe_key, key):
        raise HTTPException(status_code=400, detail="invalid_link")
    user.notify = False
    session.add(user)
    session.commit()
    return user


@router.post("/api/unsubscribe", dependencies=[Depends(limit_links)])
def unsubscribe(data: TokenIn, session: SessionDep):
    """From the link at the bottom of every notification email; works without being logged in."""
    user = unsubscribe_user(session, data.token)
    return {"username": user.username}


@router.post("/api/unsubscribe/one-click", status_code=204, dependencies=[Depends(limit_links)])
def unsubscribe_one_click(token: str, session: SessionDep):
    """The "Unsubscribe" button mail apps show (List-Unsubscribe-Post)."""
    unsubscribe_user(session, token)


# ---------- Forgotten password ----------

@router.post("/api/auth/forgot", status_code=204, dependencies=[Depends(limit_forgot)])
def forgot_password(data: ForgotIn, session: SessionDep, background: BackgroundTasks):
    """Emails a reset link to the account's confirmed address. The answer is the same whether or not the
    account exists or has an address, so it can't be used to find out about accounts."""
    user = find_user(session, data.username)
    if user is None or not user.active or not user.email:
        return
    email_limiter.check_key(f"user:{user.id}")
    session.exec(delete(PasswordReset).where(PasswordReset.user_id == user.id))
    token = secrets.token_urlsafe(32)
    session.add(PasswordReset(token_hash=hash_token(token), user_id=user.id, expires_at=now() + emails.RESET_VALID_FOR))
    session.commit()
    background.add_task(mailer.send_quietly, emails.reset_mail(user, f"{mailer.APP_URL}/?reset={token}"))


@router.post("/api/auth/reset", response_model=LoginResult, dependencies=[Depends(limit_links)])
def reset_password(data: ResetIn, session: SessionDep):
    """Opened from the reset link: sets the new password, ends every other sign-in and signs in here."""
    row = session.get(PasswordReset, hash_token(data.token))
    if row is None or as_utc(row.expires_at) < now():
        raise HTTPException(status_code=400, detail="invalid_or_expired")
    user = session.get(User, row.user_id)
    user.password_hash = hash_password(data.password)
    session.add(user)
    session.exec(delete(PasswordReset).where(PasswordReset.user_id == user.id))
    end_all_sign_ins(session, user.id)
    token = issue_token(session, user)
    session.commit()
    return LoginResult(token=token, user=to_me(user))
