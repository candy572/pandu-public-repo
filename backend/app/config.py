"""Application settings, read from environment variables (12-factor).

Every value has a safe default so the app runs from a clean clone. No secrets
are committed: the default database URL only works against the local
docker-compose database.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

from app.domain.models import RuleSettings


class Settings(BaseSettings):
    """All configuration in one place. Env vars are upper-case field names."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Business rule settings (spec section 6, "Configuration").
    as_of_date: date = date(2026, 12, 15)
    credit_price_usd: Decimal = Decimal("0.01")
    governance_mailbox: str = "ai-governance@kestrelridge.example"

    # Infrastructure.
    database_url: str = "postgresql+psycopg://fleetwatch:fleetwatch@localhost:5432/fleetwatch"
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:5173"
    max_upload_mb: int = 10

    # Optional first-run convenience: import data/ when the register is empty.
    auto_import_dir: str = ""

    def rule_settings(self) -> RuleSettings:
        """The subset of settings the pure rules engine needs."""
        return RuleSettings(
            as_of_date=self.as_of_date,
            credit_price_usd=self.credit_price_usd,
            governance_mailbox=self.governance_mailbox.strip().lower(),
        )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Cached settings instance (override in tests with ``cache_clear``)."""
    return Settings()
