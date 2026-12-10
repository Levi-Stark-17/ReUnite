from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Smart Lost & Found"
    app_env: str = "development"  # "production" turns on startup safety checks and hides /docs
    database_url: str = "sqlite:///./lostfound.db"
    secret_key: str = "dev-only-secret-change-me"
    access_token_expire_minutes: int = 60
    pbkdf2_iterations: int = 390000
    login_max_failures: int = 5
    login_lockout_seconds: int = 900
    match_threshold: float = 50.0
    match_date_window_days: int = 30
    claim_max_rejections: int = 3
    unclaimed_after_days: int = 0
    sweep_enabled: bool = True
    sweep_interval_seconds: int = 21600
    collection_max_rejections_per_email: int = 3
    cors_origins: str = "http://localhost:5173"

    # uploads
    upload_dir: str = "./uploads"
    max_upload_mb: int = 5

    # OTP
    otp_expire_minutes: int = 10
    otp_max_attempts: int = 5
    otp_resend_cooldown_seconds: int = 60
    otp_max_per_report: int = 5
    otp_max_per_email_per_hour: int = 5

    # email: "console" (dev, prints to terminal) or "smtp" (Gmail)
    email_backend: str = "console"
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from_name: str = "Smart Lost & Found"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


def production_problems(s: Settings) -> tuple[list[str], list[str]]:
    """(errors that must stop startup, warnings) for APP_ENV=production."""
    errors, warnings = [], []
    if s.app_env != "production":
        return errors, warnings
    if s.secret_key.startswith("dev-only") or len(s.secret_key) < 32:
        errors.append("SECRET_KEY must be a random value of at least 32 characters")
    if s.email_backend != "smtp":
        warnings.append("EMAIL_BACKEND is not 'smtp': OTP codes are printed to the server log, not emailed")
    return errors, warnings
