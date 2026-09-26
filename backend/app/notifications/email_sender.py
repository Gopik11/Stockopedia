"""Real email delivery via plain SMTP (`smtplib`, standard library — no
third-party API, no new dependency, no vendor account to sign up for). Works
with any SMTP provider: a Gmail app password, a transactional-email
provider's SMTP endpoint, or a self-hosted relay.

Consistent with every other optional real integration in this app
(`ai.company_synopsis`'s Anthropic call, `model_portfolio`'s yfinance calls):
if unconfigured, this raises a clear `ExternalServiceError` rather than
silently dropping the email or fabricating a "sent" result. The caller
(`app.alerts.notifier`) decides what "unconfigured" should mean for its own
flow — for the background alert job, that's log-and-continue, not crash.
"""

import smtplib
from email.message import EmailMessage

from app.core.config import settings
from app.core.exceptions import ExternalServiceError


def send_email(to_address: str, subject: str, body: str) -> None:
    if not settings.SMTP_HOST or not settings.SMTP_FROM_EMAIL:
        raise ExternalServiceError("Email delivery is not configured (SMTP_HOST/SMTP_FROM_EMAIL unset).")

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.SMTP_FROM_EMAIL
    message["To"] = to_address
    message.set_content(body)

    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as smtp:
            if settings.SMTP_USE_TLS:
                smtp.starttls()
            if settings.SMTP_USERNAME:
                smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            smtp.send_message(message)
    except (smtplib.SMTPException, OSError) as exc:
        raise ExternalServiceError(f"Failed to send email to {to_address}: {exc}") from exc
