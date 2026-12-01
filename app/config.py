"""Application configuration."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    app_name: str = "Order Management API"
    version: str = "1.0.0"
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./orders.db")
    api_prefix: str = "/api/v1"


settings = Settings()
