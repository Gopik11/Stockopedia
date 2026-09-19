import pytest
from pydantic import ValidationError

from app.core.config import DEV_BROKER_ENCRYPTION_KEY, DEV_JWT_SECRET_KEY, Settings


def test_development_env_allows_dev_default_secrets(monkeypatch):
    monkeypatch.setenv("ENV", "development")
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    monkeypatch.delenv("BROKER_ENCRYPTION_KEY", raising=False)

    settings = Settings(_env_file=None)

    assert settings.JWT_SECRET_KEY == DEV_JWT_SECRET_KEY
    assert settings.BROKER_ENCRYPTION_KEY == DEV_BROKER_ENCRYPTION_KEY


def test_production_env_rejects_dev_jwt_secret():
    with pytest.raises(ValidationError, match="JWT_SECRET_KEY"):
        Settings(
            _env_file=None,
            ENV="production",
            JWT_SECRET_KEY=DEV_JWT_SECRET_KEY,
            BROKER_ENCRYPTION_KEY="a-real-rotated-key",
        )


def test_production_env_rejects_dev_broker_encryption_key():
    with pytest.raises(ValidationError, match="BROKER_ENCRYPTION_KEY"):
        Settings(
            _env_file=None,
            ENV="production",
            JWT_SECRET_KEY="a-real-rotated-secret",
            BROKER_ENCRYPTION_KEY=DEV_BROKER_ENCRYPTION_KEY,
        )


def test_production_env_accepts_rotated_secrets():
    settings = Settings(
        _env_file=None,
        ENV="production",
        JWT_SECRET_KEY="a-real-rotated-secret",
        BROKER_ENCRYPTION_KEY="a-real-rotated-key",
    )

    assert settings.ENV == "production"


def test_production_check_is_case_insensitive_on_env_value():
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            ENV="Production",
            JWT_SECRET_KEY=DEV_JWT_SECRET_KEY,
            BROKER_ENCRYPTION_KEY="a-real-rotated-key",
        )
