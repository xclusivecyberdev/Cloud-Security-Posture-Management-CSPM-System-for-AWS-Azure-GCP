"""
Configuration settings for the CSPM platform
"""
from typing import List, Optional
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings"""

    # Application
    APP_NAME: str = "CSPM Platform"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # API
    API_V1_PREFIX: str = "/api/v1"

    # Database
    DATABASE_URL: str = Field(
        default="postgresql://cspm:cspm@localhost:5432/cspm",
        description="PostgreSQL connection string"
    )

    # Security
    JWT_SECRET_KEY: str = Field(
        default="change-this-secret-key-in-production",
        description="Secret key for JWT token generation"
    )
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

    # AWS Configuration
    AWS_ACCESS_KEY_ID: Optional[str] = None
    AWS_SECRET_ACCESS_KEY: Optional[str] = None
    AWS_DEFAULT_REGION: str = "us-east-1"
    AWS_REGIONS: List[str] = ["us-east-1", "us-west-2", "eu-west-1"]

    # Azure Configuration
    AZURE_SUBSCRIPTION_ID: Optional[str] = None
    AZURE_TENANT_ID: Optional[str] = None
    AZURE_CLIENT_ID: Optional[str] = None
    AZURE_CLIENT_SECRET: Optional[str] = None

    # GCP Configuration
    GCP_PROJECT_ID: Optional[str] = None
    GCP_CREDENTIALS_PATH: Optional[str] = None

    # Scanning Configuration
    SCAN_INTERVAL_HOURS: int = 6
    MAX_CONCURRENT_SCANS: int = 5
    SCAN_TIMEOUT_MINUTES: int = 30

    # Rule Engine
    RULES_DIRECTORY: str = "rules"
    CUSTOM_RULES_DIRECTORY: str = "rules/custom"

    # Risk Scoring
    CRITICAL_SCORE: int = 90
    HIGH_SCORE: int = 70
    MEDIUM_SCORE: int = 40
    LOW_SCORE: int = 20

    # Redis (for Celery)
    REDIS_URL: str = "redis://localhost:6379/0"

    # Celery
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/0"

    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "logs/cspm.log"

    # Export
    EXPORT_DIRECTORY: str = "exports"
    MAX_EXPORT_SIZE_MB: int = 100

    # Webhooks
    WEBHOOK_TIMEOUT_SECONDS: int = 30
    WEBHOOK_RETRY_ATTEMPTS: int = 3

    # Auto-Remediation
    AUTO_REMEDIATION_ENABLED: bool = False
    AUTO_REMEDIATION_REQUIRE_APPROVAL: bool = True
    AUTO_REMEDIATION_DRY_RUN: bool = True

    # Multi-Tenant
    MULTI_TENANT_ENABLED: bool = True

    # CORS
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:8000",
    ]

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
