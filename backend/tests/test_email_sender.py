import smtplib

import pytest

from app.core.config import settings
from app.core.exceptions import ExternalServiceError
from app.notifications import email_sender


@pytest.fixture(autouse=True)
def smtp_config(monkeypatch):
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.example.com")
    monkeypatch.setattr(settings, "SMTP_PORT", 587)
    monkeypatch.setattr(settings, "SMTP_USERNAME", "user@example.com")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "secret")
    monkeypatch.setattr(settings, "SMTP_FROM_EMAIL", "alerts@stocknova.example")
    monkeypatch.setattr(settings, "SMTP_USE_TLS", True)


class FakeSMTP:
    instances: list["FakeSMTP"] = []

    def __init__(self, host, port, timeout=None):
        self.host, self.port = host, port
        self.starttls_called = False
        self.login_args = None
        self.sent_message = None
        FakeSMTP.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def starttls(self):
        self.starttls_called = True

    def login(self, username, password):
        self.login_args = (username, password)

    def send_message(self, message):
        self.sent_message = message


@pytest.fixture(autouse=True)
def reset_fake_smtp():
    FakeSMTP.instances.clear()
    yield
    FakeSMTP.instances.clear()


def test_send_email_raises_when_not_configured(monkeypatch):
    monkeypatch.setattr(settings, "SMTP_HOST", "")
    with pytest.raises(ExternalServiceError):
        email_sender.send_email("someone@example.com", "Subject", "Body")


def test_send_email_uses_tls_and_login_and_sends(monkeypatch):
    monkeypatch.setattr(email_sender.smtplib, "SMTP", FakeSMTP)

    email_sender.send_email("someone@example.com", "Test Subject", "Test body")

    assert len(FakeSMTP.instances) == 1
    smtp = FakeSMTP.instances[0]
    assert smtp.starttls_called is True
    assert smtp.login_args == ("user@example.com", "secret")
    assert smtp.sent_message["To"] == "someone@example.com"
    assert smtp.sent_message["From"] == "alerts@stocknova.example"
    assert smtp.sent_message["Subject"] == "Test Subject"
    assert smtp.sent_message.get_content().strip() == "Test body"


def test_send_email_skips_login_when_no_username(monkeypatch):
    monkeypatch.setattr(settings, "SMTP_USERNAME", "")
    monkeypatch.setattr(email_sender.smtplib, "SMTP", FakeSMTP)

    email_sender.send_email("someone@example.com", "Subject", "Body")

    assert FakeSMTP.instances[0].login_args is None


def test_send_email_wraps_smtp_failure(monkeypatch):
    class RaisingSMTP(FakeSMTP):
        def send_message(self, message):
            raise smtplib.SMTPException("relay refused")

    monkeypatch.setattr(email_sender.smtplib, "SMTP", RaisingSMTP)

    with pytest.raises(ExternalServiceError):
        email_sender.send_email("someone@example.com", "Subject", "Body")
