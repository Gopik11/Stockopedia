import pytest
from cryptography.fernet import Fernet
from pydantic import ValidationError

from app.core.config import DEV_BROKER_ENCRYPTION_KEY, DEV_JWT_SECRET_KEY, Settings

JWT = "production-jwt-secret-with-at-least-32-bytes"
BROKER_KEY = Fernet.generate_key().decode("ascii")
DATABASE_URL = "postgresql+psycopg://stocknova:strong-password@db.internal:5432/stocknova"
REDIS_URL = "redis://:strong-redis-password@redis.internal:6379/0"


def production_settings(**overrides):
    values = {
        "_env_file": None,
        "ENV": "production",
        "JWT_SECRET_KEY": JWT,
        "BROKER_ENCRYPTION_KEY": BROKER_KEY,
        "DATABASE_URL": DATABASE_URL,
        "REDIS_URL": REDIS_URL,
        "CORS_ORIGINS": "https://app.example.com",
        "STOCKNOVA_ALLOW_INSECURE_BROKER": False,
    }
    values.update(overrides)
    return Settings(**values)


def test_development_env_allows_dev_default_secrets(monkeypatch):
    monkeypatch.setenv("ENV", "development")
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    monkeypatch.delenv("BROKER_ENCRYPTION_KEY", raising=False)
    settings = Settings(_env_file=None)
    assert settings.JWT_SECRET_KEY == DEV_JWT_SECRET_KEY
    assert settings.BROKER_ENCRYPTION_KEY == DEV_BROKER_ENCRYPTION_KEY


def test_production_env_rejects_dev_jwt_secret():
    with pytest.raises(ValidationError, match="JWT_SECRET_KEY"):
        production_settings(JWT_SECRET_KEY=DEV_JWT_SECRET_KEY)


def test_production_env_rejects_dev_broker_encryption_key():
    with pytest.raises(ValidationError, match="BROKER_ENCRYPTION_KEY"):
        production_settings(BROKER_ENCRYPTION_KEY=DEV_BROKER_ENCRYPTION_KEY)


def test_production_env_accepts_rotated_secrets():
    assert production_settings().ENV == "production"

def test_staging_env_rejects_passwordless_redis():
    with pytest.raises(ValidationError, match="Staging REDIS_URL"):
        Settings(_env_file=None, ENV="staging", REDIS_URL="redis://redis:6379/0")


def test_staging_env_accepts_authenticated_redis():
    settings = Settings(
        _env_file=None,
        ENV="staging",
        REDIS_URL="redis://:staging-redis-password@redis:6379/0",
    )
    assert settings.ENV == "staging"



def test_production_env_rejects_short_jwt_secret():
    with pytest.raises(ValidationError, match="32 characters"):
        production_settings(JWT_SECRET_KEY="short-secret")


def test_production_env_rejects_invalid_fernet_key():
    with pytest.raises(ValidationError, match="valid Fernet"):
        production_settings(BROKER_ENCRYPTION_KEY="not-a-valid-fernet-key")


def test_production_check_is_case_insensitive_on_env_value():
    with pytest.raises(ValidationError):
        production_settings(ENV="Production", JWT_SECRET_KEY=DEV_JWT_SECRET_KEY)
