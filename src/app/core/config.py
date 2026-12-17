from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.models.numbers import SmsProvider


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/quierounsms_dev"
    grizzly_sms_api_key: str = ""
    admin_token: SecretStr | None = None

    def get_provider_api_key(self, provider: SmsProvider) -> str:
        """Return the environment-configured API key for a codebase-defined SMS provider."""
        return {
            SmsProvider.GRIZZLY_SMS: self.grizzly_sms_api_key,
        }[provider]


@lru_cache
def get_settings() -> Settings:
    return Settings()