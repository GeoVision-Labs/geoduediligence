from pathlib import Path
from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root: geoduediligence/
PROJECT_ROOT = Path(__file__).resolve().parents[3]

class Settings(BaseSettings):
        """Central application configuration"""
        model_config = SettingsConfigDict(
                env_file=PROJECT_ROOT/".env",
                env_file_encoding="utf-8",
                case_sensitive=False,
                extra="ignore",
        )

        # Application
        APP_NAME: str = "GeoDueDiligence API"
        APP_VERSION: str = "1.0.0"
        DEBUG: bool = False
        API_V1_PREFIX: str = "/api/v1"


        # Database
        DATABASE_URL: SecretStr

        # Connection Pool
        DB_POOL_SIZE: int = 5
        DB_MAX_OVERFLOW: int = 10
        DB_POOL_TIMEOUT: int = 30
        DB_POOL_RECYCLE: int = 1800


        # CORS
        CORS_ORIGIN: list[str] = [
                "http://localhost:5173",
                "http://127.0.0.1:5173"
        ]

@lru_cache
def get_settings() -> Settings:
        # Return cached application settings
        return Settings()

settings = get_settings()