from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["development", "test", "production"] = "development"
    app_name: str = "KPSS Akıllı Atama Asistanı"
    api_prefix: str = "/api/v1"

    database_url: str = f"sqlite:///{(BASE_DIR / 'data' / 'kpss_local.db').as_posix()}"

    jwt_secret_key: str = Field(
        default_factory=lambda: secrets.token_urlsafe(48),
    )
    jwt_issuer: str = "kpss-akilli-atama"
    jwt_audience: str = "kpss-akilli-atama-web"
    access_token_minutes: int = 15
    refresh_token_days: int = 7

    cookie_secure: bool = False
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    enable_scheduler: bool = True
    scheduler_interval_minutes: int = 60
    seed_demo_data: bool = True
    rate_limit_enabled: bool = True

    gemini_api_key: str | None = None
    gemini_model: str = "gemini-4-hydrogen"

    # V4 Prodüksiyon & Dağıtık Altyapı Ayarları (tümü opsiyonel)
    redis_url: str | None = None
    trusted_proxy_ips: list[str] = Field(default_factory=list)

    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str | None = None
    smtp_use_tls: bool = True

    telegram_bot_token: str | None = None

    @field_validator("cors_origins", "trusted_proxy_ips", mode="before")
    @classmethod
    def _parse_str_list_fields(cls, value: object, info) -> list[str]:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        if getattr(info, "field_name", "") == "cors_origins":
            return ["http://localhost:5173"]
        return []

    def validate_runtime_security(self) -> None:
        if self.app_env == "production":
            if (
                not self.jwt_secret_key
                or len(self.jwt_secret_key) < 32
                or "CHANGE_ME" in self.jwt_secret_key
            ):
                raise ValueError(
                    "Prodüksiyon ortamında JWT_SECRET_KEY en az 32 karakterlik rastgele bir değer olmalıdır."
                )
            if not self.cookie_secure:
                raise ValueError(
                    "Prodüksiyon ortamında COOKIE_SECURE=true zorunludur."
                )


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.validate_runtime_security()
    return settings
