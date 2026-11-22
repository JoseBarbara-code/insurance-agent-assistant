"""Contact intake tests (FR-05 to FR-07, FR-11, FR-12 save failures; NFR-06, NFR-10).

Maps to report test scenarios T05 (valid/invalid/declined/abandoned intake)
and T06 (forced database failure and retry).
"""

import json
import logging
import sqlite3

import pytest

from app import create_app
from app.validation import CONSENT_VERSION

from .conftest import VALID_CONTACT, hidden_value


def form_post(client, path, token, key, contact=None, **extra):
    data = dict(contact if contact is not None else VALID_CONTACT)
    data.update(csrf_token=token, submission_key=key)
    data.update(extra)
    return client.post(path, data=data)


def post_json(client, token, payload):
    return client.post("/api/leads", json=payload, headers={"X-CSRFToken": token})


# ---------------------------------------------------------------- pages

def test_home_links_to_contact_form(client):
    html = client.get("/").get_data(as_text=True)
    assert 'href="/contact"' in html
    assert "Request contact" in html


def test_contact_form_has_labels_and_unchecked_state(client):
    resp = client.get("/contact")
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200
    for field in ("name", "email", "phone", "discussion_topic"):
        assert f'<label for="{field}">' in html
    assert 'value="Email"' in html and 'value="Phone"' in html
    assert 'name="submission_key"' in html


# ---------------------------------------------------- full browser flow

def test_valid_reviewed_submission_with_consent_saves_one_lead_and_one_job(
    client, start_form, counts, fetch_rows
):
    token, key = start_form()

    review = form_post(client, "/contact/review", token, key)
    review_html = review.get_data(as_text=True)
    assert review.status_code == 200
    assert "Review your request" in review_html
    assert VALID_CONTACT["email"] in review_html
    # Consent checkbox is present and initially unchecked.
    consent_tag = review_html.split('name="consent" value="true"')[1].split(">")[0]
    assert "checked" not in consent_tag
    assert counts() == (0, 0)

    confirm = form_post(
        client, "/api/leads", token, key, consent="true", consent_version=CONSENT_VERSION
    )
    assert confirm.status_code == 303
    assert confirm.headers["Location"].endswith("/contact/submitted")
    assert counts() == (1, 1)

    lead = fetch_rows("SELECT * FROM leads")[0]
    for field, value in VALID_CONTACT.items():
        assert lead[field] == value
    assert lead["contact_status"] == "New"
    assert lead["review_status"] == "Unreviewed"
    assert lead["consent"] == 1
    assert lead["consent_version"] == CONSENT_VERSION
    assert lead["created_at"] and lead["created_at"].endswith("Z")
    assert lead["consent_at"] == lead["created_at"]
    assert lead["contact_version"] == 1 and lead["row_version"] == 1
    assert lead["submission_key"] == key
    assert len(lead["request_fingerprint"]) == 64

    job = fetch_rows("SELECT * FROM notification_jobs")[0]
    assert job["lead_id"] == lead["lead_id"]
    assert job["status"] == "Pending"
    assert job["attempts"] == 0
    assert job["provider_message_id"] is None

    done = client.get("/contact/submitted").get_data(as_text=True)
    assert "Request saved" in done
    assert "No confirmation email is sent" in done
    assert "email was sent" not in done.lower()


def test_submitted_page_without_a_save_redirects(client):
    resp = client.get("/contact/submitted")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/contact")


# ------------------------------------------------ review, edit, cancel

def test_review_and_edit_save_nothing_and_correction_is_saved(
    client, start_form, counts, fetch_rows
):
    token, key = start_form()
    assert form_post(client, "/contact/review", token, key).status_code == 200
    assert counts() == (0, 0)

    edit = form_post(client, "/contact/edit", token, key)
    edit_html = edit.get_data(as_text=True)
    assert edit.status_code == 200
    assert 'value="Test Visitor"' in edit_html
    assert hidden_value(edit_html, "submission_key") == key
    assert counts() == (0, 0)

    corrected = dict(VALID_CONTACT, name="Corrected Visitor")
    assert form_post(client, "/contact/review", token, key, corrected).status_code == 200
    resp = form_post(
        client, "/api/leads", token, key, corrected,
        consent="true", consent_version=CONSENT_VERSION,
    )
    assert resp.status_code == 303
    assert counts() == (1, 1)
    assert fetch_rows("SELECT name FROM leads")[0]["name"] == "Corrected Visitor"


def test_cancel_saves_nothing(client, start_form, counts):
    token, key = start_form()
    form_post(client, "/contact/review", token, key)
    resp = client.get("/contact/cancelled")
    assert resp.status_code == 200
    assert "Nothing was saved" in resp.get_data(as_text=True)
    assert counts() == (0, 0)


# ---------------------------------------------------------- validation

INVALID_CASES = [
    ("name", ""),
    ("name", "   "),
    ("name", "N" * 101),
    ("name", "Bad\x00Name"),
    ("email", ""),
    ("email", "not-an-email"),
    ("email", "a@b"),
    ("email", "x" * 245 + "@example.com"),  # 257 characters
    ("phone", ""),
    ("phone", "123456"),  # 6 digits
    ("phone", "1234567890123456"),  # 16 digits
    ("phone", "555-CALL-NOW"),  # letters
    ("phone", "1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6"),  # 31 characters
    ("contact_preference", "Fax"),
    ("contact_preference", "email"),  # values are case-sensitive
    ("contact_preference", ""),
    ("discussion_topic", ""),
    ("discussion_topic", "T" * 201),
]


@pytest.mark.parametrize("field,value", INVALID_CASES)
def test_invalid_field_via_api_saves_nothing(client, api_payload, counts, field, value):
    token, payload = api_payload(**{field: value})
    resp = post_json(client, token, payload)
    assert resp.status_code == 400
    body = resp.get_json()
    assert body["saved"] is False
    assert field in body["errors"]
    assert counts() == (0, 0)


@pytest.mark.parametrize("field,value", INVALID_CASES)
def test_invalid_field_via_review_step_shows_error_and_saves_nothing(
    client, start_form, counts, field, value
):
    token, key = start_form()
    contact = dict(VALID_CONTACT, **{field: value})
    resp = form_post(client, "/contact/review", token, key, contact)
    html = resp.get_data(as_text=True)
    assert resp.status_code == 400
    assert f'id="{field}-error"' in html  # error appears beside the field
    assert counts() == (0, 0)


def test_boundary_values_are_accepted(client, api_payload, counts):
    token, payload = api_payload(
        name="N" * 100,
        email="b@" + "e" * 248 + ".com",  # 254 characters
        phone="1234567",
        contact_preference="Phone",
        discussion_topic="T" * 200,
    )
    assert len(payload["email"]) == 254
    resp = post_json(client, token, payload)
    assert resp.status_code == 201, resp.get_json()
    assert counts() == (1, 1)


@pytest.mark.parametrize(
    "overrides",
    [
        {"consent": False},
        {"consent": "true"},  # JSON must send a real boolean
        {"consent_version": "consent-v0"},
        {"submission_key": "short"},
        {"lead_id": 99},  # server-owned values cannot be supplied
        {"contact_status": "Closed"},
    ],
)
def test_invalid_consent_key_or_extra_fields_save_nothing(client, api_payload, counts, overrides):
    token, payload = api_payload(**overrides)
    resp = post_json(client, token, payload)
    assert resp.status_code == 400
    assert counts() == (0, 0)


def test_missing_consent_via_review_page_saves_nothing(client, start_form, counts):
    token, key = start_form()
    resp = form_post(client, "/api/leads", token, key, consent_version=CONSENT_VERSION)
    html = resp.get_data(as_text=True)
    assert resp.status_code == 400
    assert 'id="consent-error"' in html
    assert counts() == (0, 0)


def test_non_object_json_is_rejected(client, start_form, counts):
    token, _ = start_form()
    resp = client.post(
        "/api/leads", data="[1, 2]", content_type="application/json",
        headers={"X-CSRFToken": token},
    )
    assert resp.status_code == 400
    assert counts() == (0, 0)


def test_oversized_request_is_rejected(client, api_payload, counts):
    token, payload = api_payload(discussion_topic="x" * 20000)
    resp = post_json(client, token, payload)
    assert resp.status_code == 413
    assert counts() == (0, 0)


# ---------------------------------------------------------------- CSRF

def test_missing_csrf_token_saves_nothing(client, api_payload, counts):
    _, payload = api_payload()
    resp = client.post("/api/leads", json=payload)
    assert resp.status_code == 400
    assert resp.get_json()["error"] == "csrf_failed"
    assert counts() == (0, 0)


def test_invalid_csrf_token_saves_nothing(client, api_payload, counts):
    _, payload = api_payload()
    resp = client.post("/api/leads", json=payload, headers={"X-CSRFToken": "forged-token"})
    assert resp.status_code == 400
    assert counts() == (0, 0)


def test_form_post_without_csrf_saves_nothing(client, start_form, counts):
    _, key = start_form()
    data = dict(VALID_CONTACT, submission_key=key, consent="true", consent_version=CONSENT_VERSION)
    resp = client.post("/api/leads", data=data)
    assert resp.status_code == 400
    assert "Nothing was saved" in resp.get_data(as_text=True)
    assert counts() == (0, 0)


def test_review_step_requires_csrf(client, start_form):
    _, key = start_form()
    resp = client.post("/contact/review", data=dict(VALID_CONTACT, submission_key=key))
    assert resp.status_code == 400


def test_csrf_token_from_another_session_is_rejected(app, api_payload, counts):
    token, payload = api_payload()
    other_client = app.test_client()  # different session cookie
    resp = other_client.post("/api/leads", json=payload, headers={"X-CSRFToken": token})
    assert resp.status_code == 400
    assert counts() == (0, 0)


# ------------------------------------------------ submission key rules

def test_identical_retry_returns_same_lead_without_duplicates(client, api_payload, counts):
    token, payload = api_payload()
    first = post_json(client, token, payload)
    assert first.status_code == 201
    assert first.get_json()["saved"] is True
    lead_id = first.get_json()["lead_id"]

    for _ in range(2):
        retry = post_json(client, token, payload)
        assert retry.status_code == 200
        assert retry.get_json() == {"lead_id": lead_id, "saved": True}
    assert counts() == (1, 1)


def test_identical_retry_after_whitespace_normalization_is_same_request(client, api_payload, counts):
    token, payload = api_payload()
    assert post_json(client, token, payload).status_code == 201
    padded = dict(payload, name="  " + payload["name"] + "  ")
    assert post_json(client, token, padded).status_code == 200
    assert counts() == (1, 1)


def test_same_key_with_changed_content_is_rejected(client, api_payload, counts, fetch_rows):
    token, payload = api_payload()
    assert post_json(client, token, payload).status_code == 201

    changed = dict(payload, phone="(555) 010-0000")
    resp = post_json(client, token, changed)
    assert resp.status_code == 409
    assert resp.get_json() == {"saved": False, "error": "submission_key_conflict"}
    assert counts() == (1, 1)
    assert fetch_rows("SELECT phone FROM leads")[0]["phone"] == VALID_CONTACT["phone"]


def test_browser_double_submit_does_not_duplicate(client, start_form, counts):
    token, key = start_form()
    for _ in range(2):
        resp = form_post(
            client, "/api/leads", token, key, consent="true", consent_version=CONSENT_VERSION
        )
        assert resp.status_code == 303
    assert counts() == (1, 1)


def test_browser_changed_content_with_used_key_shows_conflict(client, start_form, counts):
    token, key = start_form()
    form_post(client, "/api/leads", token, key, consent="true", consent_version=CONSENT_VERSION)
    changed = dict(VALID_CONTACT, discussion_topic="A different topic")
    resp = form_post(
        client, "/api/leads", token, key, changed, consent="true", consent_version=CONSENT_VERSION
    )
    assert resp.status_code == 409
    assert "nothing new was saved" in resp.get_data(as_text=True)
    assert counts() == (1, 1)


# --------------------------------------------------- transaction safety

FAIL_JOB_INSERT = """
CREATE TRIGGER fail_job_insert BEFORE INSERT ON notification_jobs
BEGIN SELECT RAISE(ABORT, 'forced failure for test'); END;
"""


def _run_sql(db_path, sql):
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(sql)
    finally:
        conn.close()


def test_failed_transaction_leaves_no_partial_lead_and_retry_succeeds(
    client, api_payload, counts, db_path, caplog
):
    token, payload = api_payload()
    _run_sql(db_path, FAIL_JOB_INSERT)  # the job insert fails after the lead insert

    with caplog.at_level(logging.DEBUG):
        resp = post_json(client, token, payload)
    assert resp.status_code == 503
    assert resp.get_json() == {"saved": False, "error": "save_failed"}
    assert counts() == (0, 0)  # the lead insert was rolled back too
    assert "Lead save failed" in caplog.text
    assert VALID_CONTACT["email"] not in caplog.text
    assert VALID_CONTACT["name"] not in caplog.text

    _run_sql(db_path, "DROP TRIGGER fail_job_insert;")
    retry = post_json(client, token, payload)  # same submission key
    assert retry.status_code == 201
    assert counts() == (1, 1)


def test_failed_transaction_via_browser_keeps_details_for_retry(
    client, start_form, counts, db_path
):
    token, key = start_form()
    _run_sql(db_path, FAIL_JOB_INSERT)
    resp = form_post(
        client, "/api/leads", token, key, consent="true", consent_version=CONSENT_VERSION
    )
    html = resp.get_data(as_text=True)
    assert resp.status_code == 503
    assert "could not be saved" in html
    assert hidden_value(html, "submission_key") == key
    assert counts() == (0, 0)


# ------------------------------------------------ privacy and storage

def test_contact_details_stay_out_of_session_cookie_urls_and_logs(app, client, start_form, caplog):
    token, key = start_form()
    with caplog.at_level(logging.DEBUG):
        form_post(client, "/contact/review", token, key)
        form_post(client, "/contact/edit", token, key)
        resp = form_post(
            client, "/api/leads", token, key, consent="true", consent_version=CONSENT_VERSION
        )

    assert "?" not in resp.headers["Location"]
    for value in VALID_CONTACT.values():
        assert value not in resp.headers["Location"]
        assert value not in caplog.text

    cookie = client.get_cookie("session")
    assert cookie is not None
    serializer = app.session_interface.get_signing_serializer(app)
    session_data = json.dumps(serializer.loads(cookie.value))
    for value in VALID_CONTACT.values():
        assert value not in session_data
    assert set(serializer.loads(cookie.value)) <= {"csrf_token", "_flashes"}


def test_no_public_endpoint_lists_leads(client, api_payload):
    token, payload = api_payload()
    post_json(client, token, payload)
    resp = client.get("/api/leads")
    assert resp.status_code == 405
    assert VALID_CONTACT["email"] not in resp.get_data(as_text=True)


def test_database_is_outside_static_folder(app):
    from pathlib import Path

    db = Path(app.config["DATABASE"]).resolve()
    static = Path(app.static_folder).resolve()
    assert static not in db.parents


def test_initialization_preserves_existing_data(app, client, api_payload, counts, db_path):
    token, payload = api_payload()
    assert post_json(client, token, payload).status_code == 201
    # Re-create the app against the same database file (runs schema init again).
    create_app({"TESTING": True, "SECRET_KEY": "another-test-key", "DATABASE": str(db_path)})
    assert counts() == (1, 1)


def test_missing_secret_key_fails_fast(db_path, monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError, match="SECRET_KEY is not set"):
        create_app({"DATABASE": str(db_path)})
