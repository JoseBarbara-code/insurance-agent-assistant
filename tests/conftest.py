"""Shared pytest fixtures. Every test gets its own temporary SQLite database.

All contact details used in tests are fictional (example.com / 555 numbers).
"""

import re
import sqlite3

import pytest

from app import create_app
from app.validation import CONSENT_VERSION

# Fictional visitor used throughout the tests.
VALID_CONTACT = {
    "name": "Test Visitor",
    "email": "test.visitor@example.com",
    "phone": "(555) 010-0199",
    "contact_preference": "Email",
    "discussion_topic": "What to expect at an initial consultation",
}

_HIDDEN_RE = r'name="{name}" value="([^"]*)"'


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "test-leads.sqlite3"


@pytest.fixture
def app(db_path):
    # CSRF protection stays ENABLED in tests so CSRF checks are real.
    return create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-only-secret-key-not-used-anywhere-else",
            "DATABASE": str(db_path),
            # Never call a real AI service from tests, even if a key is in the environment.
            "ANTHROPIC_API_KEY": None,
            "OLLAMA_MODEL": None,
        }
    )


@pytest.fixture
def client(app):
    return app.test_client()


def hidden_value(html, name):
    match = re.search(_HIDDEN_RE.format(name=re.escape(name)), html)
    assert match, f"hidden field {name!r} not found"
    return match.group(1)


@pytest.fixture
def start_form(client):
    """Open the contact form and return its CSRF token and submission key."""

    def _start():
        html = client.get("/contact").get_data(as_text=True)
        return hidden_value(html, "csrf_token"), hidden_value(html, "submission_key")

    return _start


@pytest.fixture
def api_payload(start_form):
    """Build a valid JSON payload for POST /api/leads plus its CSRF token."""

    def _build(**overrides):
        token, key = start_form()
        payload = dict(VALID_CONTACT)
        payload.update(consent=True, consent_version=CONSENT_VERSION, submission_key=key)
        payload.update(overrides)
        return token, payload

    return _build


@pytest.fixture
def counts(db_path):
    """Return (lead_count, job_count) from the test database."""

    def _counts():
        conn = sqlite3.connect(db_path)
        try:
            leads = conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
            jobs = conn.execute("SELECT COUNT(*) FROM notification_jobs").fetchone()[0]
        finally:
            conn.close()
        return leads, jobs

    return _counts


@pytest.fixture
def fetch_rows(db_path):
    def _fetch(sql, params=()):
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        try:
            return [dict(r) for r in conn.execute(sql, params).fetchall()]
        finally:
            conn.close()

    return _fetch


# ------------------------------------------------------------ agent helpers

AGENT_LOGIN = "demo-agent"
AGENT_PASSWORD = "correct-horse-battery-demo"  # fictional test credential


@pytest.fixture
def agent(app):
    from app.auth import set_agent_password

    set_agent_password(app.config["DATABASE"], AGENT_LOGIN, AGENT_PASSWORD)
    return AGENT_LOGIN


def csrf_from(client, path="/login"):
    return hidden_value(client.get(path).get_data(as_text=True), "csrf_token")


@pytest.fixture
def login(agent):
    """Sign a test client in as the agent; returns the login response."""

    def _login(client, password=AGENT_PASSWORD, login_value=AGENT_LOGIN):
        token = csrf_from(client)
        return client.post(
            "/login", data={"login": login_value, "password": password, "csrf_token": token}
        )

    return _login


@pytest.fixture
def make_lead(client, start_form):
    """Save one fictional lead through the real review + consent flow; returns its ID."""

    def _make(**overrides):
        token, key = start_form()
        data = dict(VALID_CONTACT, **overrides)
        data.update(csrf_token=token, submission_key=key, consent="true",
                    consent_version=CONSENT_VERSION)
        resp = client.post("/api/leads", data=data)
        assert resp.status_code == 303
        conn = sqlite3.connect(client.application.config["DATABASE"])
        try:
            return conn.execute(
                "SELECT lead_id FROM leads WHERE submission_key = ?", (key,)
            ).fetchone()[0]
        finally:
            conn.close()

    return _make
