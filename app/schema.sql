-- Lead intake schema (Solution Design Report, Table 9: Lead and NotificationJob).
-- Uses CREATE ... IF NOT EXISTS so initialization never deletes existing data.

CREATE TABLE IF NOT EXISTS leads (
    lead_id             INTEGER PRIMARY KEY AUTOINCREMENT,
    -- Assigned once the Agent record exists (authentication step). NULL until then.
    agent_id            INTEGER,
    name                TEXT    NOT NULL CHECK (length(name) BETWEEN 1 AND 100),
    email               TEXT    NOT NULL CHECK (length(email) BETWEEN 3 AND 254),
    phone               TEXT    NOT NULL CHECK (length(phone) BETWEEN 7 AND 30),
    discussion_topic    TEXT    NOT NULL CHECK (length(discussion_topic) BETWEEN 1 AND 200),
    contact_preference  TEXT    NOT NULL CHECK (contact_preference IN ('Email', 'Phone')),
    created_at          TEXT    NOT NULL,
    consent             INTEGER NOT NULL CHECK (consent = 1),
    consent_at          TEXT    NOT NULL,
    consent_version     TEXT    NOT NULL,
    contact_status      TEXT    NOT NULL DEFAULT 'New'
                        CHECK (contact_status IN ('New', 'Contacted', 'Follow-Up', 'Closed')),
    review_status       TEXT    NOT NULL DEFAULT 'Unreviewed'
                        CHECK (review_status IN ('Unreviewed', 'Reviewed')),
    reviewed_version    INTEGER,
    contact_version     INTEGER NOT NULL DEFAULT 1,
    row_version         INTEGER NOT NULL DEFAULT 1,
    submission_key      TEXT    NOT NULL UNIQUE,
    request_fingerprint TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS notification_jobs (
    job_id              INTEGER PRIMARY KEY AUTOINCREMENT,
    -- One new-lead job per lead.
    lead_id             INTEGER NOT NULL UNIQUE REFERENCES leads (lead_id),
    status              TEXT    NOT NULL DEFAULT 'Pending'
                        CHECK (status IN ('Pending', 'Accepted', 'Failed')),
    attempts            INTEGER NOT NULL DEFAULT 0,
    next_attempt_at     TEXT,
    provider_message_id TEXT,
    error_code          TEXT
);

-- Agent authentication (C5). One agent in this prototype; see `flask create-agent`.
-- session_nonce is rotated on logout and password reset so earlier session cookies stop working.
CREATE TABLE IF NOT EXISTS agents (
    agent_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    login               TEXT    NOT NULL UNIQUE CHECK (length(login) BETWEEN 3 AND 64),
    password_hash       TEXT    NOT NULL,
    notification_email  TEXT,
    session_nonce       TEXT    NOT NULL,
    created_at          TEXT    NOT NULL
);

-- Agent-entered follow-up history (Table 9 FollowUpEvent). Append-only.
CREATE TABLE IF NOT EXISTS follow_up_events (
    event_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id             INTEGER NOT NULL REFERENCES leads (lead_id),
    agent_id            INTEGER NOT NULL REFERENCES agents (agent_id),
    channel             TEXT    NOT NULL CHECK (channel IN ('Email', 'Phone', 'Other', 'None')),
    outcome             TEXT    NOT NULL
                        CHECK (outcome IN ('New', 'Contacted', 'Follow-Up', 'Closed')),
    brief_note          TEXT    CHECK (brief_note IS NULL OR length(brief_note) <= 300),
    created_at          TEXT    NOT NULL,
    supersedes_event_id INTEGER REFERENCES follow_up_events (event_id)
);

-- Audit of agent changes to a lead (Table 9 LeadAudit). Prior contact values are not stored.
CREATE TABLE IF NOT EXISTS lead_audit (
    audit_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id             INTEGER NOT NULL REFERENCES leads (lead_id),
    agent_id            INTEGER NOT NULL REFERENCES agents (agent_id),
    action              TEXT    NOT NULL,
    old_status          TEXT,
    new_status          TEXT,
    target_version      INTEGER NOT NULL,
    reason              TEXT    CHECK (reason IS NULL OR length(reason) <= 300),
    created_at          TEXT    NOT NULL
);

-- Non-identifying metadata for each assistant reply (Table 9 ResponseEvent, NFR-04).
-- No visitor message text or contact data is stored here.
CREATE TABLE IF NOT EXISTS response_events (
    event_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at          TEXT    NOT NULL,
    route               TEXT    NOT NULL,
    generated_by        TEXT    NOT NULL,
    source_refs         TEXT    NOT NULL,
    model               TEXT,
    check_result        TEXT    NOT NULL
);
