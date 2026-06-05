"""
Centralised configuration loaded exclusively from environment variables.
Never hard-code credentials here — set them in a .env file or your shell.

Usage:
    from config import settings
    print(settings.smtp_host)
"""

import os
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv

# Load .env file if present (development convenience only — not for production).
load_dotenv()


@dataclass(frozen=True)
class Settings:
    """
    Immutable application-wide settings sourced from environment variables.

    Required env vars
    -----------------
    EMAIL_ADDRESS   : The Gmail address used to send and read emails.
    EMAIL_PASSWORD  : The Gmail App Password (NOT your account password).
                      Generate one at https://myaccount.google.com/apppasswords

    Optional env vars (sensible defaults provided)
    -----------------------------------------------
    SMTP_HOST       : SMTP server hostname          (default: smtp.gmail.com)
    SMTP_PORT       : SMTP port (TLS)               (default: 587)
    IMAP_HOST       : IMAP server hostname          (default: imap.gmail.com)
    IMAP_PORT       : IMAP port (SSL)               (default: 993)
    MAX_RETRIES     : Max send retries per email     (default: 3)
    RETRY_DELAY_SEC : Seconds between retries        (default: 5)
    LEADS_FILE      : Path to the leads Excel file  (default: data/leads.xlsx)
    """

    # ── Credentials (required) ────────────────────────────────────────────────
    email_address: str = field(default_factory=lambda: _require("EMAIL_ADDRESS"))
    email_password: str = field(default_factory=lambda: _require("EMAIL_PASSWORD"))

    # ── SMTP ──────────────────────────────────────────────────────────────────
    smtp_host: str = field(default_factory=lambda: os.getenv("SMTP_HOST", "smtp.gmail.com"))
    smtp_port: int = field(default_factory=lambda: int(os.getenv("SMTP_PORT", "587")))

    # ── IMAP ──────────────────────────────────────────────────────────────────
    imap_host: str = field(default_factory=lambda: os.getenv("IMAP_HOST", "imap.gmail.com"))
    imap_port: int = field(default_factory=lambda: int(os.getenv("IMAP_PORT", "993")))

    # ── Retry ─────────────────────────────────────────────────────────────────
    max_retries: int = field(default_factory=lambda: int(os.getenv("MAX_RETRIES", "3")))
    retry_delay_sec: int = field(default_factory=lambda: int(os.getenv("RETRY_DELAY_SEC", "5")))

    # ── Data ──────────────────────────────────────────────────────────────────
    leads_file: Path = field(
        default_factory=lambda: Path(os.getenv("LEADS_FILE", "data/leads.xlsx"))
    )


def _require(var: str) -> str:
    """
    Retrieve a required environment variable or raise a clear error.

    Args:
        var: The environment variable name.

    Returns:
        The value of the environment variable.

    Raises:
        EnvironmentError: If the variable is missing or empty.
    """
    value = os.getenv(var, "").strip()
    if not value:
        raise EnvironmentError(
            f"Required environment variable '{var}' is not set. "
            f"Add it to your .env file or shell environment."
        )
    return value


# Singleton settings instance — import and use `settings` throughout the app.
settings = Settings()
