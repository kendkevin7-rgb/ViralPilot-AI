from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_JWT_SECRET = "change-me-in-production"


class Settings(BaseSettings):
    """Application settings loaded from environment variables / backend/.env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "ViralPilot AI API"
    app_version: str = "0.1.0"
    environment: Literal["development", "testing", "production"] = "development"
    debug: bool = True
    api_v1_prefix: str = "/api/v1"

    backend_cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    frontend_base_url: str = "http://localhost:3000"

    database_url: str = "sqlite:///./viralpilot.db"

    jwt_secret: str = DEFAULT_JWT_SECRET
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "viralpilot-ai"
    jwt_audience: str = "viralpilot-ai-users"
    bcrypt_rounds: int = 12
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 14
    password_reset_token_expire_minutes: int = 30
    email_verification_token_expire_hours: int = 24
    invitation_expire_days: int = 7

    email_backend: Literal["console", "smtp"] = "console"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = True
    email_from: str = "ViralPilot AI <no-reply@viralpilot.ai>"

    default_country: str = "RW"
    default_timezone: str = "Africa/Kigali"

    upload_dir: str = "uploads"
    max_upload_size_mb: int = 20
    storage_backend: Literal["local", "s3"] = "local"
    s3_bucket: str = ""
    s3_endpoint_url: str = ""
    s3_region: str = "auto"
    s3_access_key_id: str = ""
    s3_secret_access_key: str = ""

    ai_provider: Literal["mock", "openai_compatible"] = "mock"
    ai_api_base: str = "https://api.openai.com/v1"
    ai_api_key: str = ""
    ai_model: str = "gpt-4o-mini"
    ai_timeout_seconds: int = 45

    backend_base_url: str = "http://127.0.0.1:8000"
    token_encryption_key: str = ""
    social_provider_mode: Literal["mock", "live"] = "mock"
    social_state_expire_minutes: int = 10

    trend_provider_mode: Literal["mock", "live"] = "mock"
    analytics_provider_mode: Literal["mock", "live"] = "mock"
    analytics_ingest_days: int = 30
    billing_provider_mode: Literal["mock", "live"] = "mock"
    billing_currency: str = "USD"
    billing_webhook_secret: str = "dev-mock-billing-secret"

    publisher_worker_enabled: bool = True
    publisher_poll_seconds: int = 15
    publisher_batch_size: int = 10
    publishing_max_attempts: int = 5
    publishing_retry_base_seconds: int = 30
    publishing_retry_max_seconds: int = 3600

    superadmin_email: str | None = None
    superadmin_password: str | None = None
    superadmin_name: str = "Platform Administrator"

    rate_limit_default: str = "240/minute"
    rate_limit_auth: str = "20/minute"

    @field_validator("jwt_secret")
    @classmethod
    def validate_jwt_secret(cls, value: str) -> str:
        if not value or len(value) < 16:
            raise ValueError("JWT_SECRET must be at least 16 characters long")
        return value

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.backend_cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    def validate_production_readiness(self) -> None:
        if self.is_production:
            if self.jwt_secret == DEFAULT_JWT_SECRET or len(self.jwt_secret) < 32:
                raise RuntimeError(
                    "Refusing to start in production with a weak/default JWT_SECRET. "
                    "Generate one with: "
                    'python -c "import secrets; print(secrets.token_urlsafe(48))"'
                )
            if self.debug:
                raise RuntimeError("DEBUG must be false in production")
            if not self.token_encryption_key:
                raise RuntimeError(
                    "TOKEN_ENCRYPTION_KEY is required in production. Generate a Fernet key with: "
                    'python -c "from cryptography.fernet import Fernet; '
                    'print(Fernet.generate_key().decode())"'
                )
            if self.storage_backend == "s3":
                missing = [
                    name
                    for name, value in (
                        ("S3_BUCKET", self.s3_bucket),
                        ("S3_ACCESS_KEY_ID", self.s3_access_key_id),
                        ("S3_SECRET_ACCESS_KEY", self.s3_secret_access_key),
                    )
                    if not value
                ]
                if missing:
                    raise RuntimeError(
                        "STORAGE_BACKEND=s3 requires: " + ", ".join(missing)
                    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
