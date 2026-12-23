"""Environment-based configuration for PDFMate AI.

Secrets are read only from environment variables. Never commit a real
.env file or hard-code API keys in source code.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "PDFMate AI")
    environment: str = os.getenv("ENVIRONMENT", "development")
    data_dir: Path = Path(os.getenv("DATA_DIR", "./data")).resolve()
    max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "25"))
    max_pages: int = int(os.getenv("MAX_PAGES", "500"))
    file_retention_hours: int = int(os.getenv("FILE_RETENTION_HOURS", "72"))
    dashboard_api_key: str = os.getenv("DASHBOARD_API_KEY", "")

    # AI provider (OpenAI-compatible chat completions API).
    ai_api_key: str = os.getenv("AI_API_KEY") or os.getenv("OPENAI_API_KEY", "")
    ai_base_url: str = os.getenv("AI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    ai_model: str = os.getenv("AI_MODEL", "gpt-4o-mini")

    # WhatsApp Business Cloud API.
    whatsapp_token: str = os.getenv("WHATSAPP_TOKEN", "")
    whatsapp_phone_number_id: str = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
    whatsapp_verify_token: str = os.getenv("WHATSAPP_VERIFY_TOKEN", "")
    whatsapp_app_secret: str = os.getenv("WHATSAPP_APP_SECRET", "")
    whatsapp_api_version: str = os.getenv("WHATSAPP_API_VERSION", "v21.0")

    @property
    def upload_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def output_dir(self) -> Path:
        return self.data_dir / "outputs"

    @property
    def database_path(self) -> Path:
        return self.data_dir / "pdfmate.db"

    @property
    def whatsapp_configured(self) -> bool:
        return bool(self.whatsapp_token and self.whatsapp_phone_number_id)

    @property
    def ai_configured(self) -> bool:
        return bool(self.ai_api_key)

    def ensure_directories(self) -> None:
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)


settings = Settings()
