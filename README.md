# Email Automation System

A production-ready CLI backend for automated cold-email outreach built with **Python**, **pandas**, **SMTP**, and **IMAP**. Designed with clean architecture and a modular service layer that can be extended into a full REST API with minimal changes.

---

## Overview

This system automates the entire outreach lifecycle — from sending personalised cold emails to tracking replies — all driven by a simple Excel leads file. It is built as a headless backend MVP, intentionally decoupled from any frontend or framework so it can later be wrapped with FastAPI, a task scheduler, or a web dashboard.

**Core capabilities:**
- Send personalised cold emails to leads via Gmail SMTP
- Detect replies by scanning the inbox via IMAP
- Track per-lead status (`Not Sent` → `Sent` → `Replied` / `Failed`)
- Persist state changes back to Excel atomically
- Full console + rotating-file logging with timestamps

---

## Project Structure

```
email_automation/
├── main.py                    # Pipeline orchestrator + CLI entry point
├── config.py                  # Immutable settings loaded from environment variables
├── requirements.txt           # Pinned dependencies
├── .env.example               # Credential template
├── data/
│   └── leads.xlsx             # Lead database (name, email, company, status, last_sent, reply)
├── logs/
│   └── email_automation.log   # Auto-created on first run (rotating, max 5 MB × 3 files)
├── scripts/
│   └── seed_leads.py          # One-time script to populate leads.xlsx with sample data
├── services/
│   ├── sheet_manager.py       # Excel read/write with schema validation + atomic saves
│   ├── email_sender.py        # Gmail SMTP sender with exponential-backoff retry
│   └── email_reader.py        # Gmail IMAP reader for unread reply detection
└── utils/
    ├── logger.py              # Centralised console + rotating file logger
    └── template.py            # Cold email and follow-up template engine
```

---

## Architecture

The system follows a **layered service architecture** where each module owns a single responsibility:

```
main.py  (Orchestration Layer)
    │
    ├── services/sheet_manager.py    ← Data Layer       (reads/writes leads.xlsx)
    ├── services/email_sender.py     ← Transport Layer  (SMTP outbound)
    ├── services/email_reader.py     ← Transport Layer  (IMAP inbound)
    │
    ├── utils/template.py            ← Content Layer    (email copy generation)
    └── utils/logger.py              ← Cross-Cutting    (logging everywhere)
```

### Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| **Fail-fast config** | `Settings` is a frozen dataclass — missing env vars raise `EnvironmentError` at import time, never silently mid-run |
| **Exponential backoff** | Retry delay doubles each attempt (5s → 10s → 20s); auth errors skip retries entirely since they are not recoverable |
| **Atomic Excel writes** | Data is written to a `.tmp.xlsx` file first, then renamed over the original — prevents data corruption on failure |
| **IMAP PEEK** | Uses `BODY.PEEK[HEADER.FIELDS (FROM)]` to read sender headers without marking messages as seen |
| **Status state machine** | Leads flow through `Not Sent → Sent → Replied / Failed`, making the pipeline idempotent and re-runnable |
| **No hardcoded credentials** | All secrets live in `.env` / shell environment — `config.py` never contains values |

---

## Pipeline Flow

```
Load leads.xlsx
      │
      ▼
For each lead where status == "Not Sent"
      │
      ├── Generate personalised email (name + company)
      ├── Send via Gmail SMTP (retry up to 3×)
      ├── status = "Sent"  + last_sent = <timestamp>    on success
      └── status = "Failed"                              on all retries exhausted
      │
      ▼
Fetch UNSEEN messages from Gmail INBOX (IMAP)
      │
      ├── Extract sender email from each message header
      └── Match against "Sent" leads → status = "Replied", reply = "Yes"
      │
      ▼
Save updated leads.xlsx (atomic write)
```

---

## Module Responsibilities

### `services/sheet_manager.py`
Owns all interactions with the Excel workbook. Validates that required columns (`name`, `email`, `company`, `status`, `last_sent`, `reply`) exist on load. Normalises column names and fills missing status values. Writes via a temp-file rename to prevent partial writes.

### `services/email_sender.py`
Wraps `smtplib.SMTP` with a clean context manager so connections are always closed. Implements exponential backoff with configurable `MAX_RETRIES` and `RETRY_DELAY_SEC`. Raises `EmailSendError` after exhausting retries, allowing the pipeline to mark the lead as `Failed` and continue.

### `services/email_reader.py`
Connects to Gmail over IMAP SSL. Searches for `UNSEEN` messages and extracts `From` headers using `BODY.PEEK` (non-destructive). Handles RFC-2047 encoded display names (e.g. `=?utf-8?q?...?=`). Returns a `set` of lowercase sender addresses for O(1) lookup.

### `utils/template.py`
Generates email copy as immutable `EmailContent` dataclasses. Provides two templates: `generate_cold_email()` for initial outreach and `generate_followup_email()` for follow-ups. Input validation raises `ValueError` on blank name or company.

### `utils/logger.py`
Single `get_logger(name)` function that returns a named logger with a console handler (INFO+) and a `RotatingFileHandler` (DEBUG+, 5 MB, 3 backups). Duplicate-handler guard prevents double-logging when a module is imported multiple times.

### `config.py`
Uses `python-dotenv` to load `.env` in development. All settings are fields on a frozen `Settings` dataclass — immutable after construction. Required variables are validated by `_require()` which raises a descriptive `EnvironmentError` immediately.

---

## Leads Schema

| Column | Description |
|--------|-------------|
| `name` | Recipient full name |
| `email` | Recipient email address |
| `company` | Recipient company name |
| `status` | `Not Sent` / `Sent` / `Replied` / `Failed` |
| `last_sent` | UTC timestamp of last send attempt |
| `reply` | `Yes` if a reply was detected, else empty |

---

## CLI Flags

| Flag | Behaviour |
|------|-----------|
| *(none)* | Full pipeline — send + check replies |
| `--send-only` | Only send emails, skip reply detection |
| `--read-only` | Only check replies, skip sending |
| `--dry-run` | Simulate the full pipeline without sending emails or saving changes |

---

## Extending the System

| Goal | Approach |
|------|----------|
| REST API | Wrap services in a `FastAPI` app under a new `api/` package |
| Follow-up emails | Add a follow-up pass in `main.py` calling `generate_followup_email()` for leads past N days |
| HTML emails | Add a `text/html` MIME part in `email_sender.py` |
| Scheduling | Use APScheduler or a cron job / Windows Task Scheduler calling `main.py` |
| Database backend | Replace `SheetManager` with a SQLAlchemy repository implementing the same interface |
| Multiple senders | Pool `EmailSender` instances with different credentials |
