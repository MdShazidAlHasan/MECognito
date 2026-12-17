from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    app_name: str = "MECognito API"
    environment: str = "development"
    frontend_origin: str = "http://localhost:3000"
    session_cookie_name: str = "mecognito_guest"
    session_ttl_hours: int = 24
    cookie_secure: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
