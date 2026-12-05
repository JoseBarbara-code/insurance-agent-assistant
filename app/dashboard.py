"""Private agent dashboard: saved leads, lead detail, and follow-up status updates.

Every route requires the signed-in agent (FR-09, NFR-03). Responses are marked
no-store so lead details are not kept in shared browser or proxy caches.
"""

import sqlite3

from flask import (
    Blueprint,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)

from .auth import login_required
from .db import get_db
from .lead_service import (
    CHANNELS,
    CONTACT_STATUSES,
    NOTE_MAX,
    REASON_MAX,
    REASON_REQUIRED,
    InvalidStatusChange,
    LeadNotFound,
    StaleLead,
    allowed_next_statuses,
    get_lead,
    list_leads,
    record_status_change,
)

bp = Blueprint("dashboard", __name__, url_prefix="/dashboard")


@bp.after_request
def no_store(response):
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.get("")
@login_required
def index():
    status = request.args.get("status")
    if status not in CONTACT_STATUSES:
        status = None
    leads = list_leads(get_db(), status)
    return render_template(
        "dashboard.html", leads=leads, status=status, statuses=CONTACT_STATUSES
    )


def _render_detail(lead_id, errors=None, values=None, status_code=200):
    try:
        lead, events = get_lead(get_db(), lead_id)
    except LeadNotFound:
        return render_template("dashboard_missing.html"), 404
    return (
        render_template(
            "lead_detail.html",
            lead=lead,
            events=events,
            next_statuses=allowed_next_statuses(lead["contact_status"]),
            reason_required=sorted(f"{a} to {b}" for a, b in REASON_REQUIRED),
            channels=CHANNELS,
            errors=errors or {},
            values=values or {},
            note_max=NOTE_MAX,
            reason_max=REASON_MAX,
        ),
        status_code,
    )


@bp.get("/leads/<int:lead_id>")
@login_required
def lead_detail(lead_id):
    return _render_detail(lead_id)


def _clean_text(value, limit):
    if not isinstance(value, str):
        return None, "Enter text."
    value = value.replace("\r\n", "\n").strip()
    if len(value) > limit:
        return None, f"Must be {limit} characters or fewer."
    return value, None


@bp.post("/leads/<int:lead_id>/status")
@login_required
def update_status(lead_id):
    form = request.form
    errors = {}

    new_status = form.get("new_status", "")
    if new_status not in CONTACT_STATUSES:
        errors["new_status"] = "Choose a valid status."
    channel = form.get("channel", "")
    if channel not in CHANNELS:
        errors["channel"] = "Choose how the follow-up happened."
    note, err = _clean_text(form.get("brief_note", ""), NOTE_MAX)
    if err:
        errors["brief_note"] = err
    reason, err = _clean_text(form.get("reason", ""), REASON_MAX)
    if err:
        errors["reason"] = err
    try:
        expected_version = int(form.get("row_version", ""))
    except ValueError:
        errors["form"] = "This form is out of date. Reload the lead and try again."
        expected_version = None

    values = {"new_status": new_status, "channel": channel,
              "brief_note": note or "", "reason": reason or ""}
    if errors:
        return _render_detail(lead_id, errors, values, 400)

    try:
        record_status_change(
            get_db(),
            lead_id=lead_id,
            agent_id=g.agent["agent_id"],
            expected_row_version=expected_version,
            new_status=new_status,
            channel=channel,
            note=note,
            reason=reason,
        )
    except LeadNotFound:
        return render_template("dashboard_missing.html"), 404
    except StaleLead:
        return _render_detail(
            lead_id,
            {"form": "This lead changed after you opened it, so nothing was saved. "
                     "Review the current details below and try again."},
            values,
            409,
        )
    except InvalidStatusChange as exc:
        return _render_detail(lead_id, {"new_status": exc.message}, values, 400)
    except sqlite3.Error as exc:
        current_app.logger.error("Status update failed (%s); rolled back.", type(exc).__name__)
        return _render_detail(
            lead_id, {"form": "The update could not be saved. Nothing was changed."}, values, 503
        )

    flash("Follow-up saved.", "agent")
    return redirect(url_for("dashboard.lead_detail", lead_id=lead_id), code=303)
