from functools import lru_cache
from urllib.parse import urlsplit

from cryptography.fernet import Fernet
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_JWT_SECRET_KEY = "dev-only-jwt-secret-change-me-in-production"
DEV_BROKER_ENCRYPTION_KEY = "9PAaeQtLHemWvqJQBaquhBJoZ9FTwkvCB2uH1bia2K8="


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "StockNova"
    MARKET: str = "US"
    EOD_PROVIDER: str = ""
    SYNTHETIC_DATA_ENABLED: bool = False
    ENABLE_RECOMMENDATIONS: bool = False
    ENABLE_LANGGRAPH_GRAPHS: bool = False
    ENV: str = "development"
    LOG_LEVEL: str = "INFO"
    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5432/stocknova"
    REDIS_URL: str = "redis://localhost:6379/0"
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:5173"
    MARKET_DATA_API_URL: str = "https://api.example.com"
    MARKET_DATA_API_KEY: str = ""
    FX_API_URL: str = "https://api.example.com/fx"
    CACHE_TTL_SECONDS: int = 300
    BROKER_SYNC_INTERVAL_SECONDS: int = 300
    INTELLIGENCE_PIPELINE_INTERVAL_SECONDS: int = 86400
    EVALUATION_PIPELINE_INTERVAL_SECONDS: int = 86400
    JWT_SECRET_KEY: str = DEV_JWT_SECRET_KEY
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    BROKER_ENCRYPTION_KEY: str = DEV_BROKER_ENCRYPTION_KEY
    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_MODEL: str = "claude-haiku-4-5-20251001"
    COMPANY_SYNOPSIS_CACHE_TTL_SECONDS: int = 86400
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_USE_TLS: bool = True
    ALERT_NOTIFICATION_INTERVAL_SECONDS: int = 86400
    STOCKNOVA_SUPERADMIN_EMAIL: str = ""
    STOCKNOVA_SUPERADMIN_PASSWORD: str = ""
    PUBLIC_APP_URL: str = ""
    STOCKNOVA_ALLOW_INSECURE_BROKER: bool = False
    STOCK_SIGNALS_RUN_HOUR_UTC: int = 22
    STOCK_SIGNALS_UNIVERSE_LIMIT: int = 0
    HIDDEN_GEMS_RUN_WEEKDAY: int = 5
    HIDDEN_GEMS_RUN_HOUR_UTC: int = 14
    HIDDEN_GEMS_MIN_MARKET_CAP: float = 300_000_000
    HIDDEN_GEMS_MIN_PRICE: float = 2.0
    HIDDEN_GEMS_MIN_DOLLAR_VOLUME: float = 1_000_000
    HIDDEN_GEMS_FINALISTS: int = 500
    HIDDEN_GEMS_TOP_N: int = 200
    HIDDEN_GEMS_UNIVERSE_LIMIT: int = 0
    FORECAST_TRAIN_HOUR_UTC: int = 2
    FORECAST_SCORE_HOUR_UTC: int = 23
    FORECAST_SCORE_MINUTE_UTC: int = 30
    FORECAST_BACKFILL_YEARS: int = 10
    FORECAST_UNIVERSE_LIMIT: int = 0

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @model_validator(mode="after")
    def _validate_production_configuration(self) -> "Settings":
        environment = self.ENV.lower()
        if environment in ("production", "staging"):
            redis = urlsplit(self.REDIS_URL)
            if not redis.password:
                raise ValueError(
                    f"{environment.title()} REDIS_URL must include authentication credentials."
                )
            if redis.scheme not in ("redis", "rediss"):
                raise ValueError(
                    f"{environment.title()} REDIS_URL must use redis:// or rediss://."
                )
        if environment != "production":
            return self
        if self.JWT_SECRET_KEY == DEV_JWT_SECRET_KEY or len(self.JWT_SECRET_KEY) < 32:
            raise ValueError("Production requires a unique JWT_SECRET_KEY of at least 32 characters.")
        if self.BROKER_ENCRYPTION_KEY == DEV_BROKER_ENCRYPTION_KEY:
            raise ValueError("Production requires a separately generated BROKER_ENCRYPTION_KEY.")
        try:
            Fernet(self.BROKER_ENCRYPTION_KEY.encode("ascii"))
        except (ValueError, UnicodeEncodeError):
            raise ValueError("Production BROKER_ENCRYPTION_KEY must be a valid Fernet key.") from None
        if self.DATABASE_URL.endswith("@localhost:5432/stocknova") or "postgres:postgres@" in self.DATABASE_URL:
            raise ValueError("Production DATABASE_URL must not use the checked-in local database credentials.")
        if "*" in self.cors_origins_list:
            raise ValueError("Wildcard CORS origins are forbidden in production.")
        if self.STOCKNOVA_ALLOW_INSECURE_BROKER:
            raise ValueError("STOCKNOVA_ALLOW_INSECURE_BROKER must be false in production.")
        if self.ENABLE_RECOMMENDATIONS and self.MARKET.upper() == "IN":
            raise ValueError("India recommendations require an approved regulatory/compliance configuration.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
