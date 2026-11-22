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
