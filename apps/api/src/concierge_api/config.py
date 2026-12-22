"""Application configuration loaded from environment variables."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the Concierge API."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_cors_origins: str = "http://localhost:3000,http://localhost:5173"
    admin_api_key: str = "dev-admin-api-key-change-in-prod"
    log_level: str = "INFO"

    database_url: str = "postgresql://concierge:concierge_dev_password@localhost:5432/concierge_saas"
    redis_url: str = "redis://localhost:6379/0"

    llm_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    whatsapp_api_version: str = "v26.0"
    whatsapp_verify_token: str = "dev-whatsapp-verify-token"
    whatsapp_app_secret: str = "replace-with-meta-app-secret"
    whatsapp_access_token: str = "replace-with-system-user-token"
    whatsapp_phone_number_id: str = "109876543210001"

    payfast_merchant_id: str = "10000100"
    payfast_merchant_key: str = "46f0cd694581a"
    payfast_passphrase: str = "jt7NOE43FZPn"
    payfast_sandbox: bool = True
    payfast_return_url: str = "http://localhost:3000/booking/success"
    payfast_cancel_url: str = "http://localhost:3000/booking/cancelled"
    payfast_notify_url: str = "http://localhost:8000/webhooks/payfast/itn"

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.api_cors_origins.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
