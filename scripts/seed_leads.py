"""
scripts/seed_leads.py
---------------------
Utility script to create a sample leads.xlsx with realistic test data.

Run once before your first pipeline execution:
    python scripts/seed_leads.py
"""

import pandas as pd
from pathlib import Path

LEADS_FILE = Path(__file__).resolve().parent.parent / "data" / "leads.xlsx"

SAMPLE_LEADS = [
    {
        "name": "Alice Johnson",
        "email": "alice.johnson@techcorp.io",
        "company": "TechCorp",
        "status": "Not Sent",
        "last_sent": "",
        "reply": "",
    },
    {
        "name": "Bob Martinez",
        "email": "bob.martinez@ventures.com",
        "company": "Ventures Inc.",
        "status": "Not Sent",
        "last_sent": "",
        "reply": "",
    },
    {
        "name": "Carol White",
        "email": "carol.white@growthlab.co",
        "company": "GrowthLab",
        "status": "Not Sent",
        "last_sent": "",
        "reply": "",
    },
    {
        "name": "David Kim",
        "email": "david.kim@scalable.dev",
        "company": "Scalable Dev",
        "status": "Not Sent",
        "last_sent": "",
        "reply": "",
    },
    {
        "name": "Eva Chen",
        "email": "eva.chen@nextstep.ai",
        "company": "NextStep AI",
        "status": "Not Sent",
        "last_sent": "",
        "reply": "",
    },
]


def seed() -> None:
    LEADS_FILE.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(SAMPLE_LEADS)
    df.to_excel(LEADS_FILE, index=False, engine="openpyxl")
    print(f"[OK] Created {LEADS_FILE} with {len(df)} sample lead(s).")


if __name__ == "__main__":
    seed()
