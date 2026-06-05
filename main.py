"""
main.py
-------
Entry point for the email automation pipeline.

Pipeline steps
--------------
1. Load leads from the Excel sheet.
2. Send initial emails to leads with status == "Not Sent".
3. Detect replies by reading the inbox.
4. Mark replied leads as "Replied".
5. Persist the updated sheet.

Run
---
    python main.py                # Full pipeline
    python main.py --send-only    # Only send, skip reply-check
    python main.py --read-only    # Only check replies, skip sending
    python main.py --dry-run      # Simulate without sending or saving
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from typing import Set

import pandas as pd

from config import settings
from services.email_reader import EmailReader, EmailReaderError
from services.email_sender import EmailSender, EmailSendError
from services.sheet_manager import (
    SheetManager,
    SheetManagerError,
    STATUS_NOT_SENT,
    STATUS_SENT,
    STATUS_REPLIED,
    STATUS_FAILED,
)
from utils.logger import get_logger
from utils.template import generate_cold_email

logger = get_logger(__name__)


# ─── Pipeline steps ───────────────────────────────────────────────────────────


def send_emails(
    df: pd.DataFrame,
    sender: EmailSender,
    dry_run: bool = False,
) -> pd.DataFrame:
    """
    Iterate over leads and send cold emails to those with status "Not Sent".

    Updates each row's ``status`` and ``last_sent`` in place on the returned
    DataFrame.

    Args:
        df:      The full leads DataFrame.
        sender:  A configured :class:`EmailSender` instance.
        dry_run: If ``True``, log what would happen but do not actually send.

    Returns:
        The mutated DataFrame with updated statuses and timestamps.
    """
    not_sent_mask = df["status"].str.strip() == STATUS_NOT_SENT
    targets = df[not_sent_mask]

    if targets.empty:
        logger.info("No leads with status '%s' — nothing to send.", STATUS_NOT_SENT)
        return df

    logger.info("Preparing to send emails to %d lead(s).", len(targets))
    now_utc = datetime.now(tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    for idx, row in targets.iterrows():
        name: str = row["name"].strip()
        email_addr: str = row["email"].strip()
        company: str = row["company"].strip()

        if not email_addr:
            logger.warning("Row %d — skipping: empty email address for '%s'.", idx, name)
            continue

        content = generate_cold_email(name=name, company=company)

        if dry_run:
            logger.info(
                "[DRY RUN] Would send to '%s' <%s> — subject: '%s'",
                name,
                email_addr,
                content.subject,
            )
            df.at[idx, "status"] = STATUS_SENT
            df.at[idx, "last_sent"] = now_utc
            continue

        try:
            sender.send(to=email_addr, subject=content.subject, body=content.body)
            df.at[idx, "status"] = STATUS_SENT
            df.at[idx, "last_sent"] = now_utc
        except EmailSendError as exc:
            logger.error("Failed to send email to '%s': %s", email_addr, exc)
            df.at[idx, "status"] = STATUS_FAILED

    return df


def check_replies(
    df: pd.DataFrame,
    reader: EmailReader,
    dry_run: bool = False,
) -> pd.DataFrame:
    """
    Fetch unread inbox messages and mark matching leads as "Replied".

    Args:
        df:      The full leads DataFrame.
        reader:  A configured :class:`EmailReader` instance.
        dry_run: If ``True``, log what would happen but do not mutate.

    Returns:
        The mutated DataFrame with updated reply statuses.
    """
    try:
        replied_emails: Set[str] = reader.get_replied_emails()
    except EmailReaderError as exc:
        logger.error("Could not check replies — IMAP error: %s", exc)
        return df

    if not replied_emails:
        logger.info("No new replies detected.")
        return df

    logger.info("Detected reply(ies) from %d unique sender(s).", len(replied_emails))

    sent_mask = df["status"].str.strip() == STATUS_SENT
    for idx, row in df[sent_mask].iterrows():
        if row["email"].strip().lower() in replied_emails:
            if dry_run:
                logger.info(
                    "[DRY RUN] Would mark '%s' <%s> as '%s'.",
                    row["name"],
                    row["email"],
                    STATUS_REPLIED,
                )
            else:
                df.at[idx, "status"] = STATUS_REPLIED
                df.at[idx, "reply"] = "Yes"
                logger.info(
                    "[REPLIED] Marked '%s' <%s> as '%s'.",
                    row["name"],
                    row["email"],
                    STATUS_REPLIED,
                )

    return df


# ─── CLI ──────────────────────────────────────────────────────────────────────


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="email-automation",
        description="Production email automation pipeline.",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--send-only",
        action="store_true",
        help="Only send emails; skip the reply-check step.",
    )
    group.add_argument(
        "--read-only",
        action="store_true",
        help="Only check for replies; skip the send step.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulate the pipeline without sending emails or saving changes.",
    )
    return parser.parse_args()


# ─── Main ─────────────────────────────────────────────────────────────────────


def main() -> int:
    """
    Orchestrate the full email automation pipeline.

    Returns:
        Exit code — ``0`` on success, ``1`` on unrecoverable error.
    """
    args = _parse_args()

    logger.info("=" * 60)
    logger.info("Email Automation Pipeline — started")
    if args.dry_run:
        logger.info("MODE: DRY RUN (no emails sent, no data saved)")
    logger.info("=" * 60)

    # ── 1. Load leads ─────────────────────────────────────────────────────────
    sheet = SheetManager(file_path=settings.leads_file)
    try:
        df = sheet.get_leads()
    except SheetManagerError as exc:
        logger.critical("Cannot load leads: %s", exc)
        return 1

    # ── 2. Send emails ────────────────────────────────────────────────────────
    if not args.read_only:
        sender = EmailSender()
        df = send_emails(df=df, sender=sender, dry_run=args.dry_run)

    # ── 3. Check replies ──────────────────────────────────────────────────────
    if not args.send_only:
        reader = EmailReader()
        df = check_replies(df=df, reader=reader, dry_run=args.dry_run)

    # ── 4. Persist updates ────────────────────────────────────────────────────
    if not args.dry_run:
        try:
            sheet.update_leads(df)
        except SheetManagerError as exc:
            logger.error("Failed to save updated leads: %s", exc)
            return 1

    # ── 5. Summary ────────────────────────────────────────────────────────────
    total = len(df)
    sent_count = (df["status"] == STATUS_SENT).sum()
    replied_count = (df["status"] == STATUS_REPLIED).sum()
    failed_count = (df["status"] == STATUS_FAILED).sum()
    not_sent_count = (df["status"] == STATUS_NOT_SENT).sum()

    logger.info("=" * 60)
    logger.info("Pipeline complete — Summary:")
    logger.info("  Total leads   : %d", total)
    logger.info("  Sent          : %d", sent_count)
    logger.info("  Replied       : %d", replied_count)
    logger.info("  Failed        : %d", failed_count)
    logger.info("  Not sent      : %d", not_sent_count)
    logger.info("=" * 60)

    return 0


if __name__ == "__main__":
    sys.exit(main())
