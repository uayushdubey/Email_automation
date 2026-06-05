# Email Automation System

A production-ready CLI backend for automated cold-email outreach built with Python, pandas, SMTP, and IMAP.

---

## Project Structure

```
email_automation/
├── main.py                    # Pipeline entry point
├── config.py                  # Settings loaded from environment variables
├── requirements.txt
├── .env.example               # Template — copy to .env and fill in credentials
├── data/
│   └── leads.xlsx             # Lead database (auto-created by seed script)
├── logs/
│   └── email_automation.log   # Auto-created on first run
├── scripts/
│   └── seed_leads.py          # Creates sample leads.xlsx
├── services/
│   ├── __init__.py
│   ├── sheet_manager.py       # Excel read/write with schema validation
│   ├── email_sender.py        # SMTP sender with retry + backoff
│   └── email_reader.py        # IMAP reader for reply detection
└── utils/
    ├── __init__.py
    ├── logger.py              # Centralised console + file logging
    └── template.py            # Cold email / follow-up template engine
```

---

## Prerequisites

- Python 3.10+
- A Gmail account with **2-Step Verification** enabled
- A **Gmail App Password** (see setup below)

---

## Setup

### 1. Clone / navigate to the project

```powershell
cd d:\email_automation
```

### 2. Create and activate a virtual environment

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
pip install -r requirements.txt
```

### 4. Configure credentials

```powershell
Copy-Item .env.example .env
```

Edit `.env` and fill in your values:

```env
EMAIL_ADDRESS=your_email@gmail.com
EMAIL_PASSWORD=your_16_char_app_password
```

> **How to generate a Gmail App Password**
> 1. Go to [Google Account → Security](https://myaccount.google.com/security)
> 2. Enable **2-Step Verification** (required)
> 3. Under "2-Step Verification", scroll to **App passwords**
> 4. Generate a password for "Mail" / "Windows Computer"
> 5. Copy the 16-character password into `.env`

### 5. Seed sample leads (first-time only)

```powershell
python scripts/seed_leads.py
```

This creates `data/leads.xlsx` with 5 sample leads, all with `status = Not Sent`.

---

## Running the Pipeline

### Full pipeline (send emails + check replies)

```powershell
python main.py
```

### Send emails only

```powershell
python main.py --send-only
```

### Check replies only (mark replied leads)

```powershell
python main.py --read-only
```

### Dry run (simulate without sending or saving)

```powershell
python main.py --dry-run
```

---

## How It Works

| Step | Action |
|------|--------|
| 1 | Load `data/leads.xlsx` and validate schema |
| 2 | For each lead with `status == "Not Sent"`, generate a personalised email and send via Gmail SMTP |
| 3 | On success: set `status = "Sent"`, record `last_sent` timestamp |
| 4 | On failure after 3 retries: set `status = "Failed"` |
| 5 | Read unread inbox messages via IMAP |
| 6 | Match sender addresses against sent leads → set `status = "Replied"`, `reply = "Yes"` |
| 7 | Save updated `leads.xlsx` atomically |

---

## Leads Excel Schema

| Column | Type | Description |
|--------|------|-------------|
| `name` | string | Recipient full name |
| `email` | string | Recipient email address |
| `company` | string | Recipient company name |
| `status` | string | `Not Sent` / `Sent` / `Replied` / `Failed` |
| `last_sent` | string | ISO timestamp of last send attempt |
| `reply` | string | `Yes` if reply detected, else empty |

---

## Logs

All events are logged to:
- **Console** — INFO level and above
- **`logs/email_automation.log`** — DEBUG level and above (rotating, max 5 MB × 3 files)

---

## Extending the System

| Feature | Where to add |
|---------|-------------|
| Follow-up emails | `utils/template.py` + `main.py` pipeline logic |
| HTML email support | `services/email_sender.py` → add `text/html` MIME part |
| FastAPI REST API | New `api/` package wrapping the existing services |
| Scheduling (cron) | Wrap `main.py` with APScheduler or a cron job |
| Multiple inboxes | Pass additional `EmailReader` instances |
| Database backend | Replace `SheetManager` with a SQLAlchemy repository |

---

## Environment Variables Reference

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `EMAIL_ADDRESS` | ✅ | — | Gmail address |
| `EMAIL_PASSWORD` | ✅ | — | Gmail App Password |
| `SMTP_HOST` | ❌ | `smtp.gmail.com` | SMTP hostname |
| `SMTP_PORT` | ❌ | `587` | SMTP port (TLS) |
| `IMAP_HOST` | ❌ | `imap.gmail.com` | IMAP hostname |
| `IMAP_PORT` | ❌ | `993` | IMAP port (SSL) |
| `MAX_RETRIES` | ❌ | `3` | Send retry attempts |
| `RETRY_DELAY_SEC` | ❌ | `5` | Initial retry delay (exponential backoff) |
| `LEADS_FILE` | ❌ | `data/leads.xlsx` | Path to leads workbook |
