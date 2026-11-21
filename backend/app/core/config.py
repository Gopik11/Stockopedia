from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_JWT_SECRET_KEY = "dev-only-jwt-secret-change-me-in-production"
DEV_BROKER_ENCRYPTION_KEY = "9PAaeQtLHemWvqJQBaquhBJoZ9FTwkvCB2uH1bia2K8="


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "StockNova"
    # Which market this deployment serves ("US" or "IN"); see app.markets.
    MARKET: str = "US"
    # Overrides the market's default end-of-day price source (app.markets.data).
    # "yahoo_india" = free NSE/BSE data for local/staging testing only.
    EOD_PROVIDER: str = ""
    # Buy / Hold / Sell labels on holdings signals (app.portfolio.signals).
    # Per deployment and off by default: on India, publishing recommendations
    # needs SEBI Research Analyst registration (the operator's decision).
    ENABLE_RECOMMENDATIONS: bool = False
    # LangGraph analysis endpoints (/ai/graphs/*): off until the graphs are
    # wired to real data (some nodes still return placeholders).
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

    # Empty by default: the company synopsis feature (app.ai.company_synopsis) refuses to
    # fabricate content and returns a clear 502 when this isn't set, rather than a canned
    # placeholder. Set a real key to enable it.
    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_MODEL: str = "claude-haiku-4-5-20251001"
    COMPANY_SYNOPSIS_CACHE_TTL_SECONDS: int = 86400

    # Empty by default: real alert delivery (app.notifications.email_sender) refuses to
    # fabricate a "sent" result and raises a clear error instead — the scheduled alert
    # job (app.alerts.scheduler) logs and moves on rather than crashing when this isn't
    # configured. Works with any SMTP provider: a Gmail app password, a transactional
    # email provider's SMTP endpoint, or a self-hosted relay.
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_USE_TLS: bool = True
    ALERT_NOTIFICATION_INTERVAL_SECONDS: int = 86400

    # Empty by default: no superadmin is bootstrapped until both are set (or at
    # least the email — a password is generated and printed once if omitted).
    # See app.auth.bootstrap.
    STOCKNOVA_SUPERADMIN_EMAIL: str = ""
    STOCKNOVA_SUPERADMIN_PASSWORD: str = ""
    # The frontend's public base URL (e.g. https://stocknova.com), used to print
    # complete one-time set-password links from the CLI/bootstrap. Optional: the
    # console builds links from the browser's own address.
    PUBLIC_APP_URL: str = ""

    # False by default: POST /broker/connect refuses to store real broker API
    # credentials over a connection it can't tell is TLS-protected (see
    # app.broker.router.connect). Local dev behind plain HTTP needs this set;
    # production behind a real TLS-terminating proxy never should.
    STOCKNOVA_ALLOW_INSECURE_BROKER: bool = False

    # Stock Signals Lab (app.stock_signals): the nightly run fires on weekdays
    # at this UTC hour (22 = after the US close). UNIVERSE_LIMIT caps how many
    # S&P 500 names are scored (0 = all ~500) — for local runs on a subset.
    STOCK_SIGNALS_RUN_HOUR_UTC: int = 22
    STOCK_SIGNALS_UNIVERSE_LIMIT: int = 0
    # Hidden Gems Lab (app.hidden_gems): weekly scan day (0=Mon..6=Sun) and
    # hour UTC, the universe floor, how many names get the expensive stage-3
    # data + LLM sentiment, how many are shown, and a cap for local test runs
    # (0 = the whole screened universe).
    HIDDEN_GEMS_RUN_WEEKDAY: int = 5
    HIDDEN_GEMS_RUN_HOUR_UTC: int = 14
    HIDDEN_GEMS_MIN_MARKET_CAP: float = 300_000_000
    HIDDEN_GEMS_MIN_PRICE: float = 2.0
    HIDDEN_GEMS_MIN_DOLLAR_VOLUME: float = 1_000_000
    HIDDEN_GEMS_FINALISTS: int = 500
    HIDDEN_GEMS_TOP_N: int = 200
    HIDDEN_GEMS_UNIVERSE_LIMIT: int = 0
    # Prediction layer (app.predictive.forecast): monthly walk-forward training
    # on the first Sunday of the month, nightly weekday scoring after Stock
    # Signals has ingested prices, years of history to backfill, and a cap
    # on the S&P 500 list for local runs (0 = all; held symbols always count).
    FORECAST_TRAIN_HOUR_UTC: int = 2
    FORECAST_SCORE_HOUR_UTC: int = 23
    FORECAST_SCORE_MINUTE_UTC: int = 30
    FORECAST_BACKFILL_YEARS: int = 10
    FORECAST_UNIVERSE_LIMIT: int = 0

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @model_validator(mode="after")
    def _reject_dev_secrets_in_production(self) -> "Settings":
        """A minimal but real production-hardening guard: refuses to start at
        all if `ENV=production` and either secret is still the checked-in
        development default — both defaults are public (they're committed in
        this repo's own source), so running production traffic on them is a
        real security hole, not a theoretical one. Development/test
        environments (the default) are completely unaffected."""
        if self.ENV.lower() != "production":
            return self
        if self.JWT_SECRET_KEY == DEV_JWT_SECRET_KEY:
            raise ValueError(
                "JWT_SECRET_KEY is still the checked-in development default. Set a real, unique "
                "secret (e.g. `python -c \"import secrets; print(secrets.token_urlsafe(32))\"`) "
                "before running with ENV=production."
            )
        if self.BROKER_ENCRYPTION_KEY == DEV_BROKER_ENCRYPTION_KEY:
            raise ValueError(
                "BROKER_ENCRYPTION_KEY is still the checked-in development default. Generate a real "
                "one (`python -c \"from cryptography.fernet import Fernet; "
                'print(Fernet.generate_key().decode())"`) before running with ENV=production.'
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
