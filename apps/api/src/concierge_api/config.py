"""Application configuration loaded from environment variables."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the Concierge API."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_cors_origins: str = "http://localhost:3000,http://localhost:5173"
    admin_api_key: str = "dev-admin-api-key-change-in-prod"
    log_level: str = "INFO"

    database_url: str = "postgresql://concierge:concierge_dev_password@localhost:5432/concierge_saas"
    redis_url: str = "redis://localhost:6379/0"

    llm_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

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

    def validate_production_settings(self) -> list[str]:
        """Return a list of insecure-config errors when running with app_env == 'production'."""
        if self.app_env.lower() != "production":
            return []
        errors: list[str] = []
        if not self.admin_api_key or self.admin_api_key == "dev-admin-api-key-change-in-prod":
            errors.append("ADMIN_API_KEY must be rotated from the development default.")
        if self.payfast_sandbox:
            errors.append("PAYFAST_SANDBOX must be false in production.")
        if "replace-with" in self.whatsapp_app_secret or not self.whatsapp_app_secret:
            errors.append("WHATSAPP_APP_SECRET must be set to a real Meta secret.")
        if self.llm_provider.lower() == "gemini" and (
            not self.gemini_api_key or self.gemini_api_key.startswith("AIza-replace")
        ):
            errors.append("GEMINI_API_KEY must be configured when llm_provider=gemini.")
        return errors


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
