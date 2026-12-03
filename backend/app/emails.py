"""Email notifications: writing them (in the user's language), queueing them and sending them in the background.

- Workers: an email when their jobs are marked as paid.
- Admins: an email per new entry, or an hourly / daily summary.
Emails wait UNDO_DELAY before sending; if the payment was undone or the job deleted by then, nothing is sent.
"""
import asyncio
import html
import logging
import os
import secrets
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlmodel import Session, col, delete, select

from . import mailer
from .db import engine
from .models import (
    Company,
    EmailKind,
    Job,
    JobDetail,
    Language,
    NotifyStyle,
    OutboxEmail,
    Payment,
    Role,
    User,
)

UNDO_DELAY = timedelta(minutes=5)
VERIFY_VALID_FOR = timedelta(hours=24)
RESET_VALID_FOR = timedelta(hours=1)
# Summary times (hourly / daily) are counted in this time zone
TIME_ZONE = ZoneInfo(os.environ.get("APP_TIMEZONE", "Europe/Budapest"))
MAX_DETAIL_LABELS = 3
MAX_DIGEST_JOBS = 50
MAX_ATTEMPTS = 5
CHECK_EVERY_SECONDS = 30

log = logging.getLogger("settled.mail")

CURRENCY_SYMBOLS = {"HUF": "Ft", "EUR": "€", "USD": "$"}

TEXTS = {
    Language.EN: {
        "hi": "Hi {name},",
        "verify_subject": "Confirm your email address",
        "reset_subject": "Reset your Settled password",
        "reset_body": "Someone (hopefully you) asked to reset the password of the Settled account {name}. Open this link to choose a new password. The link works for 1 hour.",
        "reset_ignore": "If you didn't ask for this, you can ignore this email: your password stays the same.",
        "verify_body": "Open this link to confirm {email} as your Settled email address. The link works for 24 hours.",
        "verify_ignore": "If you didn't ask for this, you can ignore this email.",
        "paid_subject": ("1 job marked as paid", "{n} jobs marked as paid"),
        "paid_body": ("{company} marked 1 of your jobs as paid.", "{company} marked {n} of your jobs as paid."),
        "total": "Total",
        "job_subject": "New entry from {worker}: {task}",
        "job_body": "{worker} made a new entry.",
        "job": "Job",
        "price": "Price",
        "quantity": "Quantity",
        "details": "Details",
        "more": "+{n} more",
        "digest_subject_hourly": ("1 new entry in the last hour", "{n} new entries in the last hour"),
        "digest_subject_daily": ("1 new entry today", "{n} new entries today"),
        "digest_more": "…and {n} more. Open Settled to see them all.",
        "open_app": "Open Settled",
        "footer": "You get these emails because you turned on email notifications in Settled.",
        "unsubscribe": "Unsubscribe",
    },
    Language.DE: {
        "hi": "Hallo {name},",
        "verify_subject": "Bestätigen Sie Ihre E-Mail-Adresse",
        "reset_subject": "Settled-Passwort zurücksetzen",
        "reset_body": "Jemand (hoffentlich Sie) möchte das Passwort des Settled-Kontos {name} zurücksetzen. Öffnen Sie diesen Link, um ein neues Passwort zu wählen. Der Link ist 1 Stunde gültig.",
        "reset_ignore": "Wenn Sie das nicht angefordert haben, können Sie diese E-Mail ignorieren: Ihr Passwort bleibt unverändert.",
        "verify_body": "Öffnen Sie diesen Link, um {email} als Ihre Settled-E-Mail-Adresse zu bestätigen. Der Link ist 24 Stunden gültig.",
        "verify_ignore": "Wenn Sie das nicht angefordert haben, können Sie diese E-Mail ignorieren.",
        "paid_subject": ("1 Auftrag als bezahlt markiert", "{n} Aufträge als bezahlt markiert"),
        "paid_body": ("{company} hat 1 Ihrer Aufträge als bezahlt markiert.", "{company} hat {n} Ihrer Aufträge als bezahlt markiert."),
        "total": "Gesamt",
        "job_subject": "Neuer Eintrag von {worker}: {task}",
        "job_body": "{worker} hat einen neuen Eintrag erstellt.",
        "job": "Auftrag",
        "price": "Preis",
        "quantity": "Menge",
        "details": "Details",
        "more": "+{n} weitere",
        "digest_subject_hourly": ("1 neuer Eintrag in der letzten Stunde", "{n} neue Einträge in der letzten Stunde"),
        "digest_subject_daily": ("1 neuer Eintrag heute", "{n} neue Einträge heute"),
        "digest_more": "…und {n} weitere. Öffnen Sie Settled, um alle zu sehen.",
        "open_app": "Settled öffnen",
        "footer": "Sie erhalten diese E-Mails, weil Sie E-Mail-Benachrichtigungen in Settled aktiviert haben.",
        "unsubscribe": "Abmelden",
    },
    Language.HU: {
        "hi": "Kedves {name}!",
        "verify_subject": "Erősítse meg e-mail-címét",
        "reset_subject": "Settled-jelszó visszaállítása",
        "reset_body": "Valaki (remélhetőleg Ön) a(z) {name} Settled-fiók jelszavának visszaállítását kérte. Nyissa meg ezt a linket új jelszó választásához. A link 1 óráig érvényes.",
        "reset_ignore": "Ha nem Ön kérte, nyugodtan hagyja figyelmen kívül ezt az e-mailt: a jelszava nem változik.",
        "verify_body": "Nyissa meg ezt a linket, hogy megerősítse a(z) {email} címet Settled e-mail-címeként. A link 24 óráig érvényes.",
        "verify_ignore": "Ha nem Ön kérte, nyugodtan hagyja figyelmen kívül ezt az e-mailt.",
        "paid_subject": ("1 munka kifizetve", "{n} munka kifizetve"),
        "paid_body": ("A(z) {company} 1 munkáját kifizetettnek jelölte.", "A(z) {company} {n} munkáját kifizetettnek jelölte."),
        "total": "Összesen",
        "job_subject": "Új bejegyzés – {worker}: {task}",
        "job_body": "{worker} új bejegyzést rögzített.",
        "job": "Munka",
        "price": "Ár",
        "quantity": "Mennyiség",
        "details": "Részletek",
        "more": "+{n} további",
        "digest_subject_hourly": ("1 új bejegyzés az elmúlt órában", "{n} új bejegyzés az elmúlt órában"),
        "digest_subject_daily": ("1 új bejegyzés ma", "{n} új bejegyzés ma"),
        "digest_more": "…és még {n}. Az összeset a Settledben látja.",
        "open_app": "Settled megnyitása",
        "footer": "Azért kapja ezeket az e-maileket, mert bekapcsolta az e-mail-értesítéseket a Settledben.",
        "unsubscribe": "Leiratkozás",
    },
}


def now() -> datetime:
    return datetime.now(UTC)


def as_utc(value: datetime) -> datetime:
    # SQLite gives datetimes back without a time zone; they were stored as UTC
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def text(user: User, key: str, n: int | None = None, **values) -> str:
    entry = TEXTS.get(user.language, TEXTS[Language.EN])[key]
    if isinstance(entry, tuple):
        entry = entry[0] if n == 1 else entry[1]
    return entry.format(n=n, **values)


# ---------- Formatting (same rules as the app: "4 120 Ft", "24 132.12 €") ----------

def format_amount(amount: Decimal) -> str:
    whole, decimals = f"{Decimal(amount):.2f}".split(".")
    sign = "-" if whole.startswith("-") else ""
    whole = whole.lstrip("-")
    groups = []
    while len(whole) > 3:
        groups.insert(0, whole[-3:])
        whole = whole[:-3]
    groups.insert(0, whole)
    grouped = sign + " ".join(groups)
    return grouped if decimals == "00" else f"{grouped}.{decimals}"


def format_price(amount: Decimal, currency: str) -> str:
    return f"{format_amount(amount)} {CURRENCY_SYMBOLS.get(currency, currency)}"


def format_totals(jobs: list[Job]) -> str:
    sums: dict[str, Decimal] = defaultdict(Decimal)
    for job in jobs:
        sums[job.currency] += job.unit_price * job.quantity
    return " + ".join(format_price(total, currency) for currency, total in sums.items())


def one_line(value: str, limit: int = 80) -> str:
    """For subjects: no line breaks (they would break the email header), not too long."""
    value = " ".join(value.split())
    return value if len(value) <= limit else value[: limit - 1] + "…"


# ---------- Building emails ----------

def unsubscribe_url(session: Session, user: User) -> str:
    if not user.unsubscribe_key:
        user.unsubscribe_key = secrets.token_urlsafe(24)
        session.add(user)
        session.commit()
    return f"{mailer.APP_URL}/?unsubscribe={user.id}.{user.unsubscribe_key}"


def one_click_url(link: str) -> str:
    token = link.split("unsubscribe=", 1)[1]
    return f"{mailer.APP_URL}/api/unsubscribe/one-click?token={token}"


def layout(user: User, lines: list[str], rows_html: str, rows_text: str, unsubscribe: str | None, link: str | None = None,
           link_label: str | None = None, after: list[str] | None = None) -> tuple[str, str]:
    """Returns (text, html). Every value in `lines`, `after` and the rows must already be plain text / escaped HTML."""
    after = after or []
    text_parts = [text(user, "hi", name=user.username), "", *lines]
    if rows_text:
        text_parts += ["", rows_text]
    if link:
        text_parts += ["", link]
    text_parts += after
    html_parts = [f"<p>{html.escape(text(user, 'hi', name=user.username))}</p>"]
    html_parts += [f"<p>{html.escape(line)}</p>" for line in lines]
    if rows_html:
        html_parts.append(rows_html)
    if link:
        html_parts.append(
            f'<p><a href="{html.escape(link)}" style="display:inline-block;padding:10px 16px;background:#0d6efd;'
            f'color:#fff;text-decoration:none;border-radius:6px">{html.escape(link_label or link)}</a></p>'
        )
    html_parts += [f"<p>{html.escape(line)}</p>" for line in after]
    if unsubscribe:
        footer = text(user, "footer")
        text_parts += ["", "--", footer, f"{text(user, 'unsubscribe')}: {unsubscribe}"]
        html_parts.append(
            f'<hr><p style="color:#6c757d;font-size:12px">{html.escape(footer)} '
            f'<a href="{html.escape(unsubscribe)}">{html.escape(text(user, "unsubscribe"))}</a></p>'
        )
    body = "".join(html_parts)
    page = f'<!doctype html><html><body style="font-family:Arial,sans-serif;font-size:14px;color:#212529">{body}</body></html>'
    return "\n".join(text_parts), page


def table(rows: list[tuple[str, str]]) -> tuple[str, str]:
    text_rows = "\n".join(f"{label}: {value}" for label, value in rows)
    html_rows = "".join(
        f'<tr><td style="padding:2px 12px 2px 0;color:#6c757d">{html.escape(label)}</td><td>{html.escape(value)}</td></tr>'
        for label, value in rows
    )
    return f"<table>{html_rows}</table>", text_rows


def detail_labels(user: User, labels: list[str]) -> str:
    shown = ", ".join(labels[:MAX_DETAIL_LABELS])
    if len(labels) > MAX_DETAIL_LABELS:
        shown += " " + text(user, "more", n=len(labels) - MAX_DETAIL_LABELS)
    return shown


def job_labels(session: Session, job_ids: list[int]) -> dict[int, list[str]]:
    labels: dict[int, list[str]] = defaultdict(list)
    if job_ids:
        rows = session.exec(
            select(JobDetail).where(col(JobDetail.job_id).in_(job_ids)).order_by(JobDetail.job_id, JobDetail.position)
        ).all()
        for row in rows:
            labels[row.job_id].append(row.label)
    return labels


def verification_mail(user: User, email: str, link: str) -> mailer.Mail:
    body_text, body_html = layout(
        user, [text(user, "verify_body", email=email)], "", "", None,
        link=link, link_label=text(user, "verify_subject"), after=[text(user, "verify_ignore")],
    )
    return mailer.Mail(to=email, subject=text(user, "verify_subject"), text=body_text, html=body_html)


def reset_mail(user: User, link: str) -> mailer.Mail:
    body_text, body_html = layout(
        user, [text(user, "reset_body", name=user.username)], "", "", None,
        link=link, link_label=text(user, "reset_subject"), after=[text(user, "reset_ignore")],
    )
    return mailer.Mail(to=user.email, subject=text(user, "reset_subject"), text=body_text, html=body_html)


def payment_mail(session: Session, user: User, payment: Payment) -> mailer.Mail | None:
    jobs = session.exec(select(Job).where(Job.payment_id == payment.id)).all()
    if not jobs:
        return None
    company = session.get(Company, payment.company_id)
    n = len(jobs)
    rows_html, rows_text = table([(text(user, "total"), format_totals(jobs))])
    link = unsubscribe_url(session, user)
    body_text, body_html = layout(
        user, [text(user, "paid_body", n=n, company=company.name)], rows_html, rows_text, link,
        link=mailer.APP_URL, link_label=text(user, "open_app"),
    )
    return mailer.Mail(user.email, text(user, "paid_subject", n=n), body_text, body_html, one_click_url(link))


def job_rows(session: Session, user: User, job: Job, labels: list[str]) -> list[tuple[str, str]]:
    rows = [
        (text(user, "job"), job.task_name),
        (text(user, "price"), format_price(job.unit_price, job.currency)),
        (text(user, "quantity"), str(job.quantity)),
        (text(user, "total"), format_price(job.unit_price * job.quantity, job.currency)),
    ]
    if labels:
        rows.append((text(user, "details"), detail_labels(user, labels)))
    return rows


def job_mail(session: Session, user: User, job: Job) -> mailer.Mail:
    worker = session.get(User, job.worker_id)
    labels = job_labels(session, [job.id])[job.id]
    rows_html, rows_text = table(job_rows(session, user, job, labels))
    link = unsubscribe_url(session, user)
    body_text, body_html = layout(
        user, [text(user, "job_body", worker=worker.username)], rows_html, rows_text, link,
        link=mailer.APP_URL, link_label=text(user, "open_app"),
    )
    subject = one_line(text(user, "job_subject", worker=worker.username, task=job.task_name))
    return mailer.Mail(user.email, subject, body_text, body_html, one_click_url(link))


def digest_mail(session: Session, user: User, jobs: list[Job], hourly: bool) -> mailer.Mail:
    names = {u.id: u.username for u in session.exec(select(User).where(col(User.id).in_({j.worker_id for j in jobs}))).all()}
    shown = jobs[:MAX_DIGEST_JOBS]
    labels = job_labels(session, [job.id for job in shown])
    by_worker: dict[int, list[Job]] = defaultdict(list)
    for job in shown:
        by_worker[job.worker_id].append(job)

    parts_html, parts_text = [], []
    for worker_id, worker_jobs in sorted(by_worker.items(), key=lambda item: names.get(item[0], "").casefold()):
        name = names.get(worker_id, "")
        parts_html.append(f'<h3 style="font-size:15px;margin:16px 0 4px">{html.escape(name)}</h3>')
        parts_text.append(f"== {name} ==")
        for job in worker_jobs:
            rows_html, rows_text = table(job_rows(session, user, job, labels[job.id]))
            parts_html.append(f'<div style="margin-bottom:10px">{rows_html}</div>')
            parts_text.append(rows_text + "\n")
    after = []
    if len(jobs) > MAX_DIGEST_JOBS:
        after.append(text(user, "digest_more", n=len(jobs) - MAX_DIGEST_JOBS))
    link = unsubscribe_url(session, user)
    body_text, body_html = layout(
        user, [], "".join(parts_html), "\n".join(parts_text).rstrip(), link,
        link=mailer.APP_URL, link_label=text(user, "open_app"), after=after,
    )
    subject = text(user, "digest_subject_hourly" if hourly else "digest_subject_daily", n=len(jobs))
    return mailer.Mail(user.email, subject, body_text, body_html, one_click_url(link))


# ---------- Queueing (called from the API) ----------

def wants_email(user: User | None) -> bool:
    return user is not None and user.active and user.notify and bool(user.email)


def queue_payment(session: Session, payment: Payment) -> None:
    worker = session.get(User, payment.worker_id)
    if wants_email(worker):
        session.add(OutboxEmail(user_id=worker.id, kind=EmailKind.PAYMENT, payment_id=payment.id,
                                send_after=now() + UNDO_DELAY, created_at=now()))


def cancel_payment(session: Session, payment_id: int) -> None:
    session.exec(delete(OutboxEmail).where(OutboxEmail.payment_id == payment_id))


def queue_job(session: Session, job: Job) -> None:
    """Admins who want one email per entry get one; summary admins pick the job up from its created_at."""
    admins = session.exec(select(User).where(User.company_id == job.company_id, User.role == Role.ADMIN)).all()
    for admin in admins:
        if wants_email(admin) and admin.notify_style == NotifyStyle.EACH:
            session.add(OutboxEmail(user_id=admin.id, kind=EmailKind.JOB, job_id=job.id,
                                    send_after=now() + UNDO_DELAY, created_at=now()))


def cancel_job(session: Session, job_id: int) -> None:
    session.exec(delete(OutboxEmail).where(OutboxEmail.job_id == job_id))


# ---------- Summaries ----------

def last_boundary(user: User, current: datetime) -> datetime:
    """The most recent moment a summary was due: the top of the hour (hourly) or digest_hour today/yesterday (daily)."""
    local = current.astimezone(TIME_ZONE)
    if user.notify_style == NotifyStyle.HOURLY:
        boundary = local.replace(minute=0, second=0, microsecond=0)
    else:
        boundary = local.replace(hour=user.digest_hour, minute=0, second=0, microsecond=0)
        if boundary > local:
            boundary -= timedelta(days=1)
            boundary = boundary.replace(hour=user.digest_hour)  # stays correct across clock changes
    return boundary.astimezone(UTC)


def schedule_digests(session: Session, current: datetime) -> None:
    admins = session.exec(select(User).where(
        User.role == Role.ADMIN,
        col(User.notify_style).in_([NotifyStyle.HOURLY, NotifyStyle.DAILY]),
    )).all()
    for admin in admins:
        if not wants_email(admin):
            continue
        boundary = last_boundary(admin, current)
        if admin.digest_covered_until is None:
            admin.digest_covered_until = boundary
            session.add(admin)
            continue
        covered = as_utc(admin.digest_covered_until)
        if boundary <= covered:
            continue
        # Sent UNDO_DELAY after the boundary, so jobs deleted right after being made are left out
        session.add(OutboxEmail(user_id=admin.id, kind=EmailKind.DIGEST, covers_from=covered, covers_until=boundary,
                                send_after=boundary + UNDO_DELAY, created_at=current))
        admin.digest_covered_until = boundary
        session.add(admin)
    session.commit()


def digest_jobs(session: Session, user: User, start: datetime, end: datetime) -> list[Job]:
    return session.exec(
        select(Job)
        .where(Job.company_id == user.company_id, Job.created_at > start, Job.created_at <= end)
        .order_by(Job.created_at)
    ).all()


# ---------- Sending ----------

def build(session: Session, row: OutboxEmail) -> mailer.Mail | None:
    """The email for a queued row, or None if there's nothing to send any more."""
    user = session.get(User, row.user_id)
    if not wants_email(user):
        return None
    if row.kind == EmailKind.PAYMENT:
        payment = session.get(Payment, row.payment_id)
        return payment_mail(session, user, payment) if payment is not None else None
    if row.kind == EmailKind.JOB:
        job = session.get(Job, row.job_id)
        return job_mail(session, user, job) if job is not None else None
    if row.kind == EmailKind.DIGEST:
        if user.notify_style not in (NotifyStyle.HOURLY, NotifyStyle.DAILY):
            return None
        jobs = digest_jobs(session, user, as_utc(row.covers_from), as_utc(row.covers_until))
        if not jobs:
            return None  # nothing new: no email
        return digest_mail(session, user, jobs, hourly=user.notify_style == NotifyStyle.HOURLY)
    return None


def send_due(session: Session, current: datetime) -> int:
    rows = session.exec(
        select(OutboxEmail).where(OutboxEmail.send_after <= current, OutboxEmail.attempts < MAX_ATTEMPTS)
        .order_by(OutboxEmail.send_after)
    ).all()
    sent = 0
    for row in rows:
        try:
            mail = build(session, row)
            if mail is not None:
                mailer.send(mail)
                sent += 1
            session.delete(row)
        except Exception as e:
            log.exception("Email %s failed (attempt %s)", row.id, row.attempts + 1)
            row.attempts += 1
            row.last_error = str(e)[:500]
            row.send_after = current + timedelta(minutes=5 * row.attempts)
            session.add(row)
        session.commit()
    return sent


def tick(current: datetime | None = None) -> int:
    """One round of the background sender. Returns how many emails went out."""
    current = current or now()
    with Session(engine) as session:
        schedule_digests(session, current)
        return send_due(session, current)


async def run_forever() -> None:
    while True:
        try:
            await asyncio.to_thread(tick)
        except Exception:
            log.exception("Email round failed")
        await asyncio.sleep(CHECK_EVERY_SECONDS)
