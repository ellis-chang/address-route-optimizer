"""
Core configuration settings for the application.
Uses pydantic-settings for environment variable management.
"""

from functools import lru_cache
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )
    
    # Application
    app_name: str = "Address Route Optimizer"
    app_version: str = "1.0.0"
    debug: bool = False
    
    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    
    # OCR Configuration
    tesseract_path: Optional[str] = None  # Auto-detect if not set
    ocr_confidence_threshold: float = 0.6
    max_addresses: int = 10
    
    # Image Processing
    max_image_size_mb: int = 10
    supported_formats: list[str] = ["jpg", "jpeg", "png", "bmp", "tiff"]
    
    # Geocoding (OpenStreetMap Nominatim)
    nominatim_url: str = "https://nominatim.openstreetmap.org"
    nominatim_user_agent: str = "AddressRouteOptimizer/1.0"
    geocoding_timeout: int = 10
    
    # Routing (OSRM)
    osrm_url: str = "http://router.project-osrm.org"
    routing_timeout: int = 30
    
    # Rate Limiting
    rate_limit_requests: int = 100
    rate_limit_period: int = 60  # seconds
    
    # Database
    database_url: str = "sqlite+aiosqlite:///./app.db"
    
    # AWS Configuration (for deployment)
    aws_region: str = "us-east-1"
    aws_access_key_id: Optional[str] = None
    aws_secret_access_key: Optional[str] = None
    
    # CORS
    cors_origins: list[str] = ["*"]
    
    @property
    def is_production(self) -> bool:
        """Check if running in production mode."""
        return not self.debug


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Export settings instance
settings = get_settings()
