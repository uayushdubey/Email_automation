"""
SMTP-based email sending service for Gmail.

Features
--------
- Credentials loaded from environment variables via config.
- Exponential-backoff retry mechanism (max 3 attempts by default).
- Per-email success/failure logging.
- Proper SMTP exception handling with descriptive messages.
"""

from __future__ import annotations

import smtplib
import time
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional

from config import settings
from utils.logger import get_logger

logger = get_logger(__name__)


class EmailSendError(Exception):
    """Raised when an email cannot be delivered after all retry attempts."""


class EmailSender:
    """
    Sends emails via Gmail SMTP using TLS (STARTTLS on port 587).

    All credentials are sourced from :data:`config.settings` — never
    hard-coded in this class.

    Example::

        sender = EmailSender()
        sender.send(
            to="alice@example.com",
            subject="Hello",
            body="Hi Alice, ..."
        )
    """

    def __init__(self) -> None:
        self._host: str = settings.smtp_host
        self._port: int = settings.smtp_port
        self._user: str = settings.email_address
        self._password: str = settings.email_password
        self._max_retries: int = settings.max_retries
        self._retry_delay: int = settings.retry_delay_sec

    # ── Public API ────────────────────────────────────────────────────────────

    def send(
        self,
        to: str,
        subject: str,
        body: str,
        sender_name: Optional[str] = None,
    ) -> bool:
        """
        Send a plain-text email with an automatic retry mechanism.

        Retries up to ``settings.max_retries`` times using an exponential
        backoff strategy (delay doubles on each retry).

        Args:
            to:          Recipient's email address.
            subject:     Email subject line.
            body:        Plain-text email body.
            sender_name: Optional display name for the From header.

        Returns:
            ``True`` if the email was delivered successfully.

        Raises:
            EmailSendError: If all retry attempts are exhausted.
        """
        message = self._build_message(to=to, subject=subject, body=body, sender_name=sender_name)
        last_exception: Optional[Exception] = None

        for attempt in range(1, self._max_retries + 1):
            try:
                self._deliver(message)
                logger.info(
                    "[SENT] Email delivered to '%s' — subject: '%s' (attempt %d/%d).",
                    to,
                    subject,
                    attempt,
                    self._max_retries,
                )
                return True

            except smtplib.SMTPAuthenticationError as exc:
                # Authentication errors are not retryable.
                logger.error(
                    "[AUTH ERROR] Authentication failed for '%s'. "
                    "Check EMAIL_ADDRESS and EMAIL_PASSWORD env vars. Details: %s",
                    self._user,
                    exc,
                )
                raise EmailSendError(f"SMTP authentication failed: {exc}") from exc

            except (smtplib.SMTPException, OSError) as exc:
                last_exception = exc
                delay = self._retry_delay * (2 ** (attempt - 1))  # Exponential backoff
                logger.warning(
                    "[RETRY] Attempt %d/%d failed for '%s' — %s. "
                    "Retrying in %ds...",
                    attempt,
                    self._max_retries,
                    to,
                    exc,
                    delay,
                )
                if attempt < self._max_retries:
                    time.sleep(delay)

        logger.error(
            "[FAILED] Could not send email to '%s' after %d attempt(s). Last error: %s",
            to,
            self._max_retries,
            last_exception,
        )
        raise EmailSendError(
            f"Email to '{to}' failed after {self._max_retries} attempt(s)."
        ) from last_exception

    # ── Private helpers ───────────────────────────────────────────────────────

    def _build_message(
        self,
        to: str,
        subject: str,
        body: str,
        sender_name: Optional[str],
    ) -> MIMEMultipart:
        """Construct a MIME email message."""
        msg = MIMEMultipart("alternative")
        from_header = f"{sender_name} <{self._user}>" if sender_name else self._user
        msg["From"] = from_header
        msg["To"] = to
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "plain", "utf-8"))
        return msg

    def _deliver(self, message: MIMEMultipart) -> None:
        """
        Open an SMTP connection and deliver the message.

        Uses a context manager so the connection is always closed cleanly,
        even on exception.
        """
        with smtplib.SMTP(host=self._host, port=self._port, timeout=30) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(self._user, self._password)
            server.send_message(message)
