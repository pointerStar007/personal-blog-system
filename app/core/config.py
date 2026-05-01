from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Personal Blog System"
    app_env: str = "development"
    app_debug: bool = True
    app_secret_key: str = Field(min_length=32, default="replace_with_a_long_random_secret")
    app_cookie_secure: bool = False
    app_upload_dir: str = "uploads"
    app_upload_max_mb: int = 20
    database_url: str = "mysql+pymysql://ai_env_bot123:ai_env_bot123@127.0.0.1:3306/ai_env"
    access_token_expire_minutes: int = 60 * 24

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
