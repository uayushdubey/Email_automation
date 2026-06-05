"""
Manages reading and writing the leads Excel file using pandas.

Responsibilities
----------------
- Load leads from an Excel workbook.
- Validate that all required columns are present.
- Provide typed accessor / mutator helpers.
- Persist changes back to disk atomically (write then rename).
"""

from __future__ import annotations

from pathlib import Path
from typing import List

import pandas as pd

from utils.logger import get_logger

logger = get_logger(__name__)

# ─── Schema ───────────────────────────────────────────────────────────────────
REQUIRED_COLUMNS: List[str] = [
    "name",
    "email",
    "company",
    "status",
    "last_sent",
    "reply",
]

# ─── Status constants ─────────────────────────────────────────────────────────
STATUS_NOT_SENT = "Not Sent"
STATUS_SENT = "Sent"
STATUS_REPLIED = "Replied"
STATUS_FAILED = "Failed"


class SheetManagerError(Exception):
    """Raised when the leads sheet cannot be loaded or is structurally invalid."""


class SheetManager:
    """
    Encapsulates all interactions with the leads Excel file.

    Args:
        file_path: Absolute or relative path to the ``.xlsx`` workbook.

    Raises:
        SheetManagerError: On missing file, corrupt file, or missing columns.
    """

    def __init__(self, file_path: Path) -> None:
        self._file_path = Path(file_path)
        self._df: pd.DataFrame = pd.DataFrame()

    # ── Public API ────────────────────────────────────────────────────────────

    def get_leads(self) -> pd.DataFrame:
        """
        Load and return all leads from the Excel file.

        The returned DataFrame is a fresh copy — mutations will not be
        persisted until :meth:`update_leads` is called.

        Returns:
            A :class:`pandas.DataFrame` containing the leads data.

        Raises:
            SheetManagerError: If the file is missing, unreadable, or has
                               invalid columns.
        """
        self._df = self._load()
        logger.info("Loaded %d lead record(s) from '%s'.", len(self._df), self._file_path)
        return self._df.copy()

    def update_leads(self, df: pd.DataFrame) -> None:
        """
        Persist an updated DataFrame back to the Excel file.

        Uses a write-then-rename strategy: the new data is first written to a
        temporary file and then atomically moved over the original, preventing
        data loss on write errors.

        Args:
            df: The updated leads DataFrame.

        Raises:
            SheetManagerError: If the file cannot be written.
        """
        tmp_path = self._file_path.with_suffix(".tmp.xlsx")
        try:
            df.to_excel(tmp_path, index=False, engine="openpyxl")
            tmp_path.replace(self._file_path)
            logger.info(
                "Persisted %d lead record(s) to '%s'.", len(df), self._file_path
            )
        except Exception as exc:
            tmp_path.unlink(missing_ok=True)
            raise SheetManagerError(
                f"Failed to save leads to '{self._file_path}': {exc}"
            ) from exc

    # ── Private helpers ───────────────────────────────────────────────────────

    def _load(self) -> pd.DataFrame:
        """Read the Excel file and validate its schema."""
        if not self._file_path.exists():
            raise SheetManagerError(
                f"Leads file not found: '{self._file_path}'. "
                "Create it or adjust the LEADS_FILE environment variable."
            )

        try:
            df = pd.read_excel(self._file_path, engine="openpyxl", dtype=str)
        except Exception as exc:
            raise SheetManagerError(
                f"Could not read '{self._file_path}' — the file may be "
                f"corrupted or in an unsupported format: {exc}"
            ) from exc

        # Normalise column names (strip whitespace, lower-case).
        df.columns = [col.strip().lower() for col in df.columns]

        missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
        if missing:
            raise SheetManagerError(
                f"The following required columns are missing from "
                f"'{self._file_path}': {missing}. "
                f"Expected columns: {REQUIRED_COLUMNS}"
            )

        # Fill NaN in string columns to avoid downstream type errors.
        for col in REQUIRED_COLUMNS:
            df[col] = df[col].fillna("").astype(str)

        # Enforce default status for blank entries.
        df.loc[df["status"].str.strip() == "", "status"] = STATUS_NOT_SENT

        logger.debug(
            "Schema validated — columns present: %s", list(df.columns)
        )
        return df
