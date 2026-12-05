"""C6 Lead service: saves a confirmed lead and its notification job together.

Design references: Solution Design Report Section 7.3 (Persistence and review),
NFR-06 (consent and review), NFR-10 (reliability), and Table 13 (Confirmed
visitor intake -> New + Unreviewed and one Pending notification job).
"""

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone

FINGERPRINT_FIELDS = (
    "name",
    "email",
    "phone",
    "contact_preference",
    "discussion_topic",
    "consent_version",
)


class SubmissionConflict(Exception):
    """The submission key was already used with different content."""


@dataclass(frozen=True)
class SaveResult:
    lead_id: int
    created: bool  # False when an identical earlier submission was found


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def fingerprint(clean):
    """Stable hash of the visitor-supplied content of a submission."""
    payload = {field: clean[field] for field in FINGERPRINT_FIELDS}
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def save_confirmed_lead(conn, clean):
    """Save one lead and one Pending notification job in a single transaction.

    - Same submission key and same content: returns the existing lead ID.
    - Same submission key and different content: raises SubmissionConflict.
    - Any failure rolls back both inserts, so neither row remains.
    """
    fp = fingerprint(clean)
    now = utc_now()

    conn.execute("BEGIN IMMEDIATE")
    try:
        existing = conn.execute(
            "SELECT lead_id, request_fingerprint FROM leads WHERE submission_key = ?",
            (clean["submission_key"],),
        ).fetchone()
        if existing is not None:
            conn.execute("ROLLBACK")
            if existing["request_fingerprint"] == fp:
                return SaveResult(lead_id=existing["lead_id"], created=False)
            raise SubmissionConflict()

        cur = conn.execute(
            """
            INSERT INTO leads (
                name, email, phone, discussion_topic, contact_preference,
                created_at, consent, consent_at, consent_version,
                contact_status, review_status, contact_version, row_version,
                submission_key, request_fingerprint
            ) VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?, 'New', 'Unreviewed', 1, 1, ?, ?)
            """,
            (
                clean["name"],
                clean["email"],
                clean["phone"],
                clean["discussion_topic"],
                clean["contact_preference"],
                now,
                now,
                clean["consent_version"],
                clean["submission_key"],
                fp,
            ),
        )
        lead_id = cur.lastrowid

        conn.execute(
            """
            INSERT INTO notification_jobs (lead_id, status, attempts, next_attempt_at)
            VALUES (?, 'Pending', 0, ?)
            """,
            (lead_id, now),
        )
        conn.execute("COMMIT")
        return SaveResult(lead_id=lead_id, created=True)
    except SubmissionConflict:
        raise
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise


# ---------------------------------------------------------------------------
# Agent review: dashboard reads and follow-up status changes (FR-09, FR-10).
# Only the dashboard blueprint calls these, and only for a signed-in agent.
# ---------------------------------------------------------------------------

CONTACT_STATUSES = ("New", "Contacted", "Follow-Up", "Closed")
CHANNELS = ("Email", "Phone", "Other", "None")
NOTE_MAX = 300
REASON_MAX = 300

# Table 13: New -> Contacted; New/Contacted -> Follow-Up; Follow-Up -> Contacted;
# any active state -> Closed. Reopening Closed or correcting back to New needs a reason.
ALLOWED_TRANSITIONS = {
    "New": {"Contacted", "Follow-Up", "Closed"},
    "Contacted": {"Follow-Up", "Closed", "New"},
    "Follow-Up": {"Contacted", "Closed", "New"},
    "Closed": {"Follow-Up"},
}
REASON_REQUIRED = {("Closed", "Follow-Up"), ("Contacted", "New"), ("Follow-Up", "New")}


class LeadNotFound(Exception):
    pass


class StaleLead(Exception):
    """The lead changed after the agent loaded it (row_version mismatch)."""


class InvalidStatusChange(Exception):
    def __init__(self, message):
        super().__init__(message)
        self.message = message


def allowed_next_statuses(current):
    """Statuses the agent may choose next. The current status means 'add a note only'."""
    options = sorted(ALLOWED_TRANSITIONS.get(current, ()), key=CONTACT_STATUSES.index)
    if current != "Closed":
        options = [current] + options
    return options


def transition_problem(old, new, note, reason):
    """Return a message explaining why the change is not allowed, or None."""
    if new not in CONTACT_STATUSES:
        return "Choose a valid status."
    if new == old:
        if old == "Closed":
            return "This lead is Closed. Reopen it as Follow-Up to add more history."
        if not note:
            return "To keep the same status, add a brief note describing the follow-up."
        return None
    if new not in ALLOWED_TRANSITIONS[old]:
        return f"A lead cannot move from {old} to {new}."
    if (old, new) in REASON_REQUIRED and not reason:
        return f"Moving from {old} to {new} requires a reason."
    return None


def list_leads(conn, status=None):
    sql = """
        SELECT l.lead_id, l.name, l.contact_preference, l.discussion_topic, l.created_at,
               l.contact_status, l.review_status, j.status AS notification_status
        FROM leads l LEFT JOIN notification_jobs j ON j.lead_id = l.lead_id
    """
    params = ()
    if status in CONTACT_STATUSES:
        sql += " WHERE l.contact_status = ?"
        params = (status,)
    sql += " ORDER BY l.created_at DESC, l.lead_id DESC"
    return conn.execute(sql, params).fetchall()


def get_lead(conn, lead_id):
    lead = conn.execute(
        """
        SELECT l.*, j.status AS notification_status, j.attempts AS notification_attempts
        FROM leads l LEFT JOIN notification_jobs j ON j.lead_id = l.lead_id
        WHERE l.lead_id = ?
        """,
        (lead_id,),
    ).fetchone()
    if lead is None:
        raise LeadNotFound()
    events = conn.execute(
        """
        SELECT e.*, a.login AS agent_login
        FROM follow_up_events e JOIN agents a ON a.agent_id = e.agent_id
        WHERE e.lead_id = ? ORDER BY e.event_id DESC
        """,
        (lead_id,),
    ).fetchall()
    return lead, events


def record_status_change(conn, *, lead_id, agent_id, expected_row_version, new_status,
                         channel, note, reason):
    """Change contact status and append one follow-up event and one audit row, atomically.

    Status-only changes increment row_version but keep contact_version and review status.
    Raises LeadNotFound, StaleLead, or InvalidStatusChange; nothing is written in those cases.
    """
    now = utc_now()
    conn.execute("BEGIN IMMEDIATE")
    try:
        lead = conn.execute(
            "SELECT contact_status, row_version FROM leads WHERE lead_id = ?", (lead_id,)
        ).fetchone()
        if lead is None:
            raise LeadNotFound()
        if lead["row_version"] != expected_row_version:
            raise StaleLead()
        old = lead["contact_status"]
        problem = transition_problem(old, new_status, note, reason)
        if problem:
            raise InvalidStatusChange(problem)

        new_version = expected_row_version + 1
        conn.execute(
            "UPDATE leads SET contact_status = ?, row_version = ? "
            "WHERE lead_id = ? AND row_version = ?",
            (new_status, new_version, lead_id, expected_row_version),
        )
        conn.execute(
            """
            INSERT INTO follow_up_events (lead_id, agent_id, channel, outcome, brief_note, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (lead_id, agent_id, channel, new_status, note or None, now),
        )
        conn.execute(
            """
            INSERT INTO lead_audit (lead_id, agent_id, action, old_status, new_status,
                                    target_version, reason, created_at)
            VALUES (?, ?, 'status_change', ?, ?, ?, ?, ?)
            """,
            (lead_id, agent_id, old, new_status, new_version, reason or None, now),
        )
        conn.execute("COMMIT")
        return new_version
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
