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
