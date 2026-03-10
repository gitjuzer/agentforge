from pydantic import ConfigDict
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Database
    DATABASE_URL: str = "postgresql://user:password@localhost/agentforge"
    DATABASE_ECHO: bool = False

    # API
    API_TITLE: str = "AgentForge API"
    API_VERSION: str = "0.1.0"
    DEBUG: bool = False

    # CORS
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:8080"]
    CORS_CREDENTIALS: bool = True
    CORS_METHODS: list[str] = ["*"]
    CORS_HEADERS: list[str] = ["*"]

    # Authentication & API Keys
    ANTHROPIC_API_KEY: str = ""
    SECRET_KEY: str = "your-secret-key-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Vector Database
    CHROMADB_PATH: str = "./chromadb"
    CHROMADB_HOST: str = "localhost"
    CHROMADB_PORT: int = 8000

    # Model Configuration
    DEFAULT_MODEL: str = "opus"
    MODEL_TIMEOUT_SECONDS: int = 300

    # Memory Configuration
    MEMORY_MAX_ENTRIES: int = 10000
    MEMORY_CLEANUP_INTERVAL: int = 3600

    # Logging
    LOG_LEVEL: str = "INFO"

    model_config = ConfigDict(env_file=".env", case_sensitive=True)


settings = Settings()
