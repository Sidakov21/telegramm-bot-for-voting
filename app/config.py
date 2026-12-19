from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        
    )

    bot_token: str = Field(alias="BOT_TOKEN")
    database_url: str = Field(alias="DATABASE_URL")
    hmac_secret: str = Field(alias="HMAC_SECRET")
    admin_telegram_ids: str = Field(default="", alias="ADMIN_TELEGRAM_IDS")
    event_name: str = Field(default="ЭКСПО", alias="EVENT_NAME")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    projects_per_page: int = Field(default=8, alias="PROJECTS_PER_PAGE")

    def get_admin_ids(self) -> list[int]:
        if not self.admin_telegram_ids:
            return []
        parts = str(self.admin_telegram_ids).replace(";", ",").split(",")
        return [int(p.strip()) for p in parts if p.strip().replace("-", "").isdigit()]

    def is_admin(self, telegram_id: int) -> bool:
        return telegram_id in self.get_admin_ids()


@lru_cache
def get_settings() -> Settings:
    return Settings()
