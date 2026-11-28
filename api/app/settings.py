"""Application settings loaded from environment variables.

Environment variables are the only source of configuration (PLAN.md section 2);
see api/.env.example for the documented list. Security guards live here so the
process refuses to start in unsafe configurations (AGENTS.md hard rules 5 and 11).
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

AppEnv = Literal["local", "production"]
ExtractorKind = Literal["groq", "fake"]

# Workspace cookie: random token, only its SHA-256 hash is stored (PLAN.md, Identity).
WORKSPACE_COOKIE_NAME = "authguard_ws"
WORKSPACE_COOKIE_MAX_AGE_SECONDS = 60 * 60 * 24 * 365

# Quota model from PLAN.md: 3 extractions per workspace lifetime, Pro: 100 per period.
FREE_EXTRACTION_LIMIT = 3
PRO_EXTRACTION_LIMIT = 100

# Letter text is untrusted input: cap the length before it reaches any consumer.
INPUT_MAX_CHARS = 20_000


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: AppEnv = "local"
    database_url: str = "postgresql+asyncpg://authguard:authguard@localhost:5432/authguard"
    app_url: str = "http://localhost:3000"
    api_url: str = "http://localhost:8000"
    daily_extraction_cap: int = Field(default=1000, ge=1)
    extractor: ExtractorKind = "fake"

    groq_api_key: SecretStr | None = None
    groq_model: str = "openai/gpt-oss-20b"

    stripe_secret_key: SecretStr | None = None
    stripe_price_id: str | None = None
    stripe_webhook_secret: SecretStr | None = None

    @model_validator(mode="after")
    def _enforce_guards(self) -> Settings:
        # Hard rule 5: only Stripe test keys are allowed.
        if self.stripe_secret_key is not None:
            key = self.stripe_secret_key.get_secret_value()
            if not key.startswith("sk_test_"):
                message = "STRIPE_SECRET_KEY must be a test-mode key (sk_test_)."
                raise ValueError(message)
        # Hard rule 11: the fake extractor and seed scripts must refuse production.
        if self.app_env == "production" and self.extractor == "fake":
            message = "EXTRACTOR=fake is not allowed when APP_ENV=production."
            raise ValueError(message)
        return self

    @property
    def cookie_secure(self) -> bool:
        """The workspace cookie is Secure only in production deployments."""
        return self.app_env == "production"

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"
