"""
Email template engine for generating professional cold-outreach emails.
Accepts lead data and returns a rendered subject + body tuple.
"""

from dataclasses import dataclass
from textwrap import dedent


@dataclass(frozen=True)
class EmailContent:
    """Immutable container for a rendered email's subject and body."""

    subject: str
    body: str


def generate_cold_email(name: str, company: str) -> EmailContent:
    """
    Generate a concise, professional cold-outreach email.

    The copy is intentionally brief, personalised, and avoids spam-trigger
    phrases to maximise deliverability.

    Args:
        name:    The recipient's first name (used for personalisation).
        company: The recipient's company name.

    Returns:
        An :class:`EmailContent` dataclass with ``subject`` and ``body``.

    Example::

        content = generate_cold_email("Alice", "Acme Corp")
        print(content.subject)
        print(content.body)
    """
    if not name or not name.strip():
        raise ValueError("Recipient name must not be empty.")
    if not company or not company.strip():
        raise ValueError("Company name must not be empty.")

    first_name = name.strip().split()[0].capitalize()
    company = company.strip()

    subject = f"Quick question for {company}"

    body = dedent(f"""\
        Hi {first_name},

        I hope this message finds you well.

        I came across {company} and was genuinely impressed by what your team \
is building. I wanted to reach out because I believe there's a meaningful \
opportunity for us to collaborate.

        We help companies like yours streamline operations and accelerate \
growth — and I'd love to explore whether there's a fit.

        Would you be open to a brief 15-minute call this week or next? I'll \
keep it focused and respect your time.

        Looking forward to connecting.

        Best regards,
        [Your Name]
        [Your Title] | [Your Company]
        [Your Phone] | [Your Website]
    """)

    return EmailContent(subject=subject, body=body)


def generate_followup_email(name: str, company: str, days_since_sent: int) -> EmailContent:
    """
    Generate a polite follow-up email for leads that have not yet replied.

    Args:
        name:             The recipient's first name.
        company:          The recipient's company name.
        days_since_sent:  Number of days elapsed since the initial outreach.

    Returns:
        An :class:`EmailContent` dataclass with ``subject`` and ``body``.
    """
    if not name or not name.strip():
        raise ValueError("Recipient name must not be empty.")
    if not company or not company.strip():
        raise ValueError("Company name must not be empty.")

    first_name = name.strip().split()[0].capitalize()
    company = company.strip()

    subject = f"Following up — {company}"

    body = dedent(f"""\
        Hi {first_name},

        I wanted to follow up on my previous message from {days_since_sent} \
day(s) ago. I understand inboxes can get busy, so I'll keep this short.

        Is there a better time or person I should be speaking with at \
{company}? I'm happy to adjust.

        Thanks for your time, and I look forward to hearing from you.

        Best regards,
        [Your Name]
        [Your Title] | [Your Company]
        [Your Phone] | [Your Website]
    """)

    return EmailContent(subject=subject, body=body)
