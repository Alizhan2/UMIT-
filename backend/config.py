"""Application configuration via environment variables."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # App
    ENVIRONMENT: str = "development"
    SECRET_KEY: str = "change-me"

    # Database
    DATABASE_URL: str = "postgresql://umit:umit_pass@localhost:5432/umit_db"

    # JWT
    JWT_SECRET_KEY: str = "super-secret-jwt-key"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Ollama
    OLLAMA_HOST: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.1:8b"
    OLLAMA_TIMEOUT: int = 120

    # Proprietary Model (CBC-based MLP)
    PROPRIETARY_MODEL_PATH: str = "./ml/models/current/"
    MODEL_VERSION: str = "1.0.0"

    # Vision Model (EfficientNetB3, trained in Colab)
    VISION_MODEL_PATH: str = "./backend/models/best_model_10ep.pth"
    VISION_MODEL_VERSION: str = "efficientnet_b3_colab_v1"

    # CORS
    ALLOWED_ORIGINS: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    # Logging
    LOG_LEVEL: str = "INFO"


settings = Settings()
