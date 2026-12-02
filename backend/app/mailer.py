"""Sends email, or only writes it to the server log until a mail service is set up.

Settings (environment variables):
    MAIL_MODE      "log" (default: print emails, send nothing) or "smtp"
    SMTP_HOST      e.g. smtp-relay.brevo.com
    SMTP_PORT      587 (STARTTLS, default) or 465 (SSL)
    SMTP_USERNAME
    SMTP_PASSWORD
    MAIL_FROM      e.g. "Settled <noreply@settled.com>"
    APP_URL        where the app is opened, used in links (default http://localhost:5173)
"""
import logging
import os
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import make_msgid

MAIL_MODE = os.environ.get("MAIL_MODE", "log")
SMTP_HOST = os.environ.get("SMTP_HOST", "")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USERNAME = os.environ.get("SMTP_USERNAME", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
MAIL_FROM = os.environ.get("MAIL_FROM", "Settled <noreply@localhost>")
APP_URL = os.environ.get("APP_URL", "http://localhost:5173").rstrip("/")

log = logging.getLogger("settled.mail")
if not log.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(levelname)s:     [mail] %(message)s"))
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    log.propagate = False


@dataclass
class Mail:
    to: str
    subject: str
    text: str
    html: str
    # Lets mail apps show an "Unsubscribe" button (one click, RFC 8058)
    unsubscribe_url: str | None = None


# In "log" mode the last emails are also kept here (used by tests)
sent_log: list[Mail] = []


def build_message(mail: Mail) -> EmailMessage:
    message = EmailMessage()
    message["From"] = MAIL_FROM
    message["To"] = mail.to
    message["Subject"] = mail.subject
    message["Message-ID"] = make_msgid(domain=MAIL_FROM.rsplit("@", 1)[-1].strip("> ") or "localhost")
    if mail.unsubscribe_url:
        message["List-Unsubscribe"] = f"<{mail.unsubscribe_url}>"
        message["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
    message.set_content(mail.text)
    message.add_alternative(mail.html, subtype="html")
    return message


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
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, context=context, timeout=20) as smtp:
            smtp.login(SMTP_USERNAME, SMTP_PASSWORD)
            smtp.send_message(message)
    else:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20) as smtp:
            smtp.starttls(context=context)
            smtp.login(SMTP_USERNAME, SMTP_PASSWORD)
            smtp.send_message(message)
    log.info("Sent to %s: %s", mail.to, mail.subject)


def send_quietly(mail: Mail) -> None:
    """For emails sent right away (confirmation links): a failure is logged, never shown as an app error."""
    try:
        send(mail)
    except Exception:
        log.exception("Could not send email to %s", mail.to)
