"""`flask seed-demo`: adds three FICTIONAL leads for demonstrations.

Leads are saved through the normal C6 lead service (save_confirmed_lead), so each
one also gets its Pending notification job. Fixed submission keys make the command
safe to run more than once: repeated runs return the existing leads.
All names use example.com addresses and 555 phone numbers.
"""

import click
from flask import current_app
from flask.cli import with_appcontext

from .db import connect
from .lead_service import save_confirmed_lead
from .validation import CONSENT_VERSION, validate_submission

DEMO_LEADS = [
    {
        "name": "Avery Demo",
        "email": "avery.demo@example.com",
        "phone": "(555) 010-0101",
        "contact_preference": "Email",
        "discussion_topic": "What to expect at an initial consultation",
        "submission_key": "demo-seed-key-0001",
    },
    {
        "name": "Jordan Sample",
        "email": "jordan.sample@example.com",
        "phone": "555-010-0102",
        "contact_preference": "Phone",
        "discussion_topic": "General questions about working with an agent",
        "submission_key": "demo-seed-key-0002",
    },
    {
        "name": "Riley Placeholder",
        "email": "riley.placeholder@example.com",
        "phone": "555.010.0103",
        "contact_preference": "Email",
        "discussion_topic": "Would like to talk about planning ahead",
        "submission_key": "demo-seed-key-0003",
    },
]


def seed_demo(db_path):
    conn = connect(db_path)
    created = 0
    try:
        for lead in DEMO_LEADS:
            data = dict(lead, consent="true", consent_version=CONSENT_VERSION)
            clean, errors = validate_submission(data, is_json=False)
            if errors:  # pragma: no cover - guards the fixed demo data above
                raise click.ClickException(f"Demo lead failed validation: {sorted(errors)}")
            if save_confirmed_lead(conn, clean).created:
                created += 1
    finally:
        conn.close()
    return created


@click.command("seed-demo")
@with_appcontext
def seed_demo_command():
    """Add three fictional demo leads (safe to run repeatedly)."""
    created = seed_demo(current_app.config["DATABASE"])
    click.echo(f"Demo leads added: {created} (existing demo leads are not duplicated).")
