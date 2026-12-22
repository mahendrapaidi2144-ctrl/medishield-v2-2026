"""All settings come from environment variables (12-factor).
Locally they come from docker-compose / .env, on Kubernetes from the Helm chart
(ConfigMap values + a Secret that Sealed Secrets decrypts)."""
import os


class Settings:
    app_version: str = os.getenv("APP_VERSION", "2.0.0")
    git_sha: str = os.getenv("GIT_SHA", "local")
    cloud_target: str = os.getenv("CLOUD_TARGET", "local")  # local | azure | gcp | aws
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./medishield.db")

    # AI reviewer: "gemini" when a key is set, otherwise the offline rule engine
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    ai_timeout_seconds: float = float(os.getenv("AI_TIMEOUT_SECONDS", "20"))
    min_confidence: float = float(os.getenv("AI_MIN_CONFIDENCE", "0.6"))

    # Business rules
    high_value_limit: float = float(os.getenv("HIGH_VALUE_LIMIT_INR", "100000"))
    max_report_bytes: int = int(os.getenv("MAX_REPORT_BYTES", str(2 * 1024 * 1024)))

    # Reviewer desk (manual review). Sent as the X-Reviewer-Key header.
    reviewer_api_key: str = os.getenv("REVIEWER_API_KEY", "change-me")

    # Chaos switches, used on Day 3 to make the alerts fire
    chaos_error_rate: float = float(os.getenv("CHAOS_ERROR_RATE", "0"))
    chaos_latency_ms: int = int(os.getenv("CHAOS_LATENCY_MS", "0"))

    @property
    def ai_engine(self) -> str:
        return "gemini" if self.gemini_api_key else "rules"


settings = Settings()
