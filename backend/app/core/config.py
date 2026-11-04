from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    ENVIRONMENT: str = "development"
    PROJECT_NAME: str = "Oceraa Backend"

    # Database
    DATABASE_URL: str = "postgresql://postgres:devpassword@localhost:5432/oceraa_dev"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # MinIO / S3
    S3_ENDPOINT: Optional[str] = "http://localhost:9000"
    S3_ACCESS_KEY: str = "minioadmin"
    S3_SECRET_KEY: str = "miniopassword"
    S3_BUCKET: str = "oceraa-scans"
    S3_REGION: str = "ap-south-1"

    # Security & JWT
    SECRET_KEY: str = "oceraa-development-super-secret-key-change-in-production-min-32-chars"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # AI Model Gateway & Evaluation
    MODEL_PROVIDER: str = "gemini/gemini-1.5-pro"
    EVALUATION_RATE_LIMIT_RPM: int = 50
    LLM_RETRY_INITIAL_DELAY: float = 2.0
    LLM_RETRY_MAX_DELAY: float = 30.0
    LLM_RETRY_MAX_ATTEMPTS: int = 4

    # Local Air-Gapped Model Inference
    LOCAL_INFERENCE_ENDPOINT: Optional[str] = None
    LOCAL_INFERENCE_MODEL: str = "Qwen/Qwen2-VL-7B-Instruct"
    LOCAL_INFERENCE_API_KEY: Optional[str] = None
    LOCAL_INFERENCE_TIMEOUT: float = 60.0
    LOCAL_INFERENCE_ALLOW_FALLBACK: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
