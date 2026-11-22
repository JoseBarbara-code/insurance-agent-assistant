"""Public contact intake: form -> review -> consent -> POST /api/leads.

Privacy approach: nothing is stored on the server until the visitor confirms.
Between steps, the visitor's own values travel only in POST request bodies
(hidden form fields on the review page). They are never placed in URLs, in
the Flask session cookie, or in log messages.
"""

import secrets
import sqlite3

from flask import (
    Blueprint,
    current_app,
    flash,
    get_flashed_messages,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)

from .db import get_db
from .lead_service import SubmissionConflict, save_confirmed_lead
from .validation import (
    CONSENT_TEXT,
    CONSENT_VERSION,
    CONTACT_FIELDS,
    CONTACT_PREFERENCES,
    valid_submission_key,
    validate_contact,
    validate_submission,
)

bp = Blueprint("intake", __name__)

_SAVED_FLASH = "lead-saved"


def _new_submission_key():
    return secrets.token_urlsafe(24)


def _render_form(values=None, errors=None, submission_key=None, status=200):
    return (
        render_template(
            "contact.html",
            values=values or {},
            errors=errors or {},
            submission_key=submission_key or _new_submission_key(),
            preferences=CONTACT_PREFERENCES,
        ),
        status,
    )


def _render_review(values, submission_key, errors=None, status=200):
    return (
        render_template(
            "contact_review.html",
            values=values,
            errors=errors or {},
            submission_key=submission_key,
            consent_text=CONSENT_TEXT,
            consent_version=CONSENT_VERSION,
        ),
        status,
    )


def _render_message(title, message, status):
    return render_template("contact_message.html", title=title, message=message), status


def _expired_form_page():
    return _render_message(
        "Please start again",
        "This form is no longer valid. Nothing was saved. Please start a new contact request.",
        400,
    )


@bp.get("/contact")
def contact_form():
    return _render_form()


@bp.post("/contact/review")
def contact_review():
    key = request.form.get("submission_key")
    if not valid_submission_key(key):
        return _expired_form_page()
    clean, errors = validate_contact(request.form)
    if errors:
        return _render_form(clean, errors, key, status=400)
    return _render_review(clean, key)


@bp.post("/contact/edit")
def contact_edit():
    key = request.form.get("submission_key")
    if not valid_submission_key(key):
        return _expired_form_page()
    values = {f: request.form.get(f, "") for f in CONTACT_FIELDS}
    return _render_form(values, None, key)


@bp.get("/contact/cancelled")
def contact_cancelled():
    return _render_message(
        "Request cancelled",
        "Your contact request was cancelled. Nothing was saved.",
        200,
    )


@bp.get("/contact/submitted")
def contact_submitted():
    # Shown only right after a confirmed save, so the page cannot imply false success.
    if _SAVED_FLASH not in get_flashed_messages():
        return redirect(url_for("intake.contact_form"))
    return render_template("contact_submitted.html")


@bp.post("/api/leads")
def create_lead():
    """Interface I2. Accepts JSON (API clients) or form data (the review page)."""
    is_json = request.is_json
    if is_json:
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify(saved=False, errors={"form": "Request body must be a JSON object."}), 400
    else:
        data = request.form

    clean, errors = validate_submission(data, is_json=is_json)
    if errors:
        if is_json:
            return jsonify(saved=False, errors=errors), 400
        if "submission_key" in errors or "form" in errors:
            return _expired_form_page()
        if any(f in errors for f in CONTACT_FIELDS):
            return _render_form(clean, errors, clean["submission_key"], status=400)
        return _render_review(clean, clean["submission_key"], errors, status=400)

    try:
        result = save_confirmed_lead(get_db(), clean)
    except SubmissionConflict:
        if is_json:
            return jsonify(saved=False, error="submission_key_conflict"), 409
        return _render_message(
            "Request already sent",
            "A request was already sent from this form with different details, so nothing "
            "new was saved. To send different details, please start a new request.",
            409,
        )
    except sqlite3.Error as exc:
        # Log the failure type only; never log submitted contact details.
        current_app.logger.error("Lead save failed (%s); transaction rolled back.", type(exc).__name__)
        if is_json:
            return jsonify(saved=False, error="save_failed"), 503
        return _render_review(
            clean,
            clean["submission_key"],
            {"save": "Your request could not be saved, and nothing was stored. Please try again."},
            status=503,
        )

    if is_json:
        return jsonify(lead_id=result.lead_id, saved=True), (201 if result.created else 200)
    flash(_SAVED_FLASH)
    return redirect(url_for("intake.contact_submitted"), code=303)
