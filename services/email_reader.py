"""
IMAP-based inbox reader for detecting replies from leads.

Features
--------
- Connects to Gmail IMAP over SSL.
- Fetches only UNSEEN messages.
- Extracts sender email addresses.
- Returns a set of emails that have replied.
- Handles connection errors gracefully.
"""

from __future__ import annotations

import email
import imaplib
from email.header import decode_header
from typing import Set

from config import settings
from utils.logger import get_logger

logger = get_logger(__name__)


class EmailReaderError(Exception):
    """Raised when the IMAP connection or fetch operation fails critically."""


class EmailReader:
    """
    Reads unread inbox messages via IMAP SSL and extracts sender addresses.

    Credentials are sourced from :data:`config.settings`.

    Example::

        reader = EmailReader()
        replied_emails = reader.get_replied_emails()
    """

    def __init__(self) -> None:
        self._host: str = settings.imap_host
        self._port: int = settings.imap_port
        self._user: str = settings.email_address
        self._password: str = settings.email_password

    # ── Public API ────────────────────────────────────────────────────────────

    def get_replied_emails(self) -> Set[str]:
        """
        Connect to the inbox, fetch all UNSEEN messages, and return a set of
        sender email addresses.

        Unread messages are marked as seen by the IMAP server upon fetch with
        the default ``\\Seen`` flag.  To preserve the unread state, the
        ``BODY.PEEK`` specifier is used so we inspect headers without
        side-effects.

        Returns:
            A :class:`set` of lowercase email addresses from unread senders.

        Raises:
            EmailReaderError: If the IMAP connection or login fails.
        """
        try:
            mail = self._connect()
        except EmailReaderError:
            raise  # Already logged — re-raise for the caller.

        replied: Set[str] = set()

        try:
            mail.select("INBOX")
            status, message_ids = mail.search(None, "UNSEEN")

            if status != "OK":
                logger.warning("IMAP search returned non-OK status: %s", status)
                return replied

            ids = message_ids[0].split()
            logger.info("Found %d unread message(s) in INBOX.", len(ids))

            for msg_id in ids:
                sender = self._extract_sender(mail, msg_id)
                if sender:
                    replied.add(sender.lower())
                    logger.debug("Unread message from: %s", sender)

        except imaplib.IMAP4.error as exc:
            logger.error("IMAP error while fetching messages: %s", exc)
        finally:
            self._disconnect(mail)

        logger.info(
            "Identified %d unique sender(s) from unread messages.", len(replied)
        )
        return replied

    # ── Private helpers ───────────────────────────────────────────────────────

    def _connect(self) -> imaplib.IMAP4_SSL:
        """
        Establish an authenticated IMAP SSL connection.

        Returns:
            An authenticated :class:`imaplib.IMAP4_SSL` connection.

        Raises:
            EmailReaderError: On connection or authentication failure.
        """
        try:
            logger.debug("Connecting to IMAP host '%s:%d'.", self._host, self._port)
            mail = imaplib.IMAP4_SSL(host=self._host, port=self._port)
            mail.login(self._user, self._password)
            logger.debug("IMAP login successful for '%s'.", self._user)
            return mail
        except imaplib.IMAP4.error as exc:
            logger.error(
                "IMAP authentication failed for '%s': %s. "
                "Verify EMAIL_ADDRESS and EMAIL_PASSWORD.",
                self._user,
                exc,
            )
            raise EmailReaderError(f"IMAP connection/auth error: {exc}") from exc
        except OSError as exc:
            logger.error("Network error connecting to IMAP server: %s", exc)
            raise EmailReaderError(f"IMAP network error: {exc}") from exc

    def _disconnect(self, mail: imaplib.IMAP4_SSL) -> None:
        """Safely log out and close the IMAP connection."""
        try:
            mail.close()
            mail.logout()
            logger.debug("IMAP connection closed.")
        except Exception as exc:  # noqa: BLE001
            logger.warning("Error while closing IMAP connection: %s", exc)

    def _extract_sender(self, mail: imaplib.IMAP4_SSL, msg_id: bytes) -> str:
        """
        Fetch a message's headers and parse the sender's email address.

        Uses ``BODY.PEEK[HEADER.FIELDS (FROM)]`` to avoid marking the message
        as read during inspection.

        Args:
            mail:   An authenticated IMAP connection.
            msg_id: The raw message ID bytes as returned by ``mail.search``.

        Returns:
            The sender's email address, or an empty string if parsing fails.
        """
        try:
            status, data = mail.fetch(msg_id, "(BODY.PEEK[HEADER.FIELDS (FROM)])")
            if status != "OK" or not data or data[0] is None:
                return ""

            raw_header: bytes = data[0][1]  # type: ignore[index]
            msg = email.message_from_bytes(raw_header)
            from_header: str = msg.get("From", "")
            return self._parse_email_address(from_header)

        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to parse sender for message ID %s: %s", msg_id, exc)
            return ""

    @staticmethod
    def _parse_email_address(from_header: str) -> str:
        """
        Extract a clean email address from a raw ``From`` header value.

        Handles formats such as:
        - ``alice@example.com``
        - ``"Alice Smith" <alice@example.com>``
        - RFC-2047 encoded display names.

        Args:
            from_header: The raw ``From`` header string.

        Returns:
            The bare email address, or an empty string if not found.
        """
        if not from_header:
            return ""

        # Decode RFC-2047 encoded words (e.g., =?utf-8?q?...?=).
        decoded_parts = decode_header(from_header)
        decoded = ""
        for part, charset in decoded_parts:
            if isinstance(part, bytes):
                decoded += part.decode(charset or "utf-8", errors="replace")
            else:
                decoded += part

        # Extract the bare email from "Name <email>" format.
        if "<" in decoded and ">" in decoded:
            start = decoded.rfind("<") + 1
            end = decoded.rfind(">")
            return decoded[start:end].strip()

        return decoded.strip()
