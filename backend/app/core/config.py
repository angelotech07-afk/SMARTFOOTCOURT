from functools import lru_cache
from pathlib import Path
import secrets
from typing import List
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    APP_NAME: str = "SmartFoodCourt"
    APP_ENV: str = "development"
    DEBUG: bool = True

    SECRET_KEY: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720

    DATABASE_URL: str = ""
    USE_SQLITE_FALLBACK: bool = False
    SQLITE_FALLBACK_URL: str = f"sqlite:///{(ROOT_DIR / 'smartcanteen_dev.db').as_posix()}"
    AUTO_SEED_ON_STARTUP: bool = False

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    FRONTEND_URL: str = ""
    CORS_ORIGIN_REGEX: str = ""

    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""
    ALLOW_SIMULATED_PAYMENT_FALLBACK: bool = True

    QR_HMAC_SECRET: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    QR_EXPIRY_HOURS: int = 12

    UPLOAD_DIR: str = str(ROOT_DIR / "backend" / "static" / "uploads")
    MAX_UPLOAD_MB: int = 5
    ML_MODELS_DIR: str = str(ROOT_DIR / "ml_models")

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> List[str]:
        origins = [o.strip().rstrip("/") for o in self.CORS_ORIGINS.split(",") if o.strip()]
        if self.FRONTEND_URL.strip():
            fe = self.FRONTEND_URL.strip().rstrip("/")
            if fe not in origins:
                origins.append(fe)
        return origins

    @property
    def razorpay_configured(self) -> bool:
        return bool(self.RAZORPAY_KEY_ID.strip() and self.RAZORPAY_KEY_SECRET.strip())

    @property
    def resolved_upload_dir(self) -> Path:
        p = Path(self.UPLOAD_DIR)
        return p if p.is_absolute() else (ROOT_DIR / p).resolve()

    @property
    def resolved_ml_models_dir(self) -> Path:
        p = Path(self.ML_MODELS_DIR)
        return p if p.is_absolute() else (ROOT_DIR / p).resolve()

    @property
    def active_database_url(self) -> str:
        if self.USE_SQLITE_FALLBACK:
            url = self.SQLITE_FALLBACK_URL
            if url.startswith("sqlite:///./"):
                rel = url[len("sqlite:///./"):]
                return f"sqlite:///{(ROOT_DIR / rel).as_posix()}"
            return url
        url = self.DATABASE_URL.strip()
        if not url:
            raise ValueError("DATABASE_URL must be configured when USE_SQLITE_FALLBACK=false.")
        if url.startswith("postgres://"):
            url = "postgresql+psycopg2://" + url[len("postgres://"):]
        elif url.startswith("postgresql://"):
            url = "postgresql+psycopg2://" + url[len("postgresql://"):]
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
