"""Server-side validation for visitor contact intake.

Rules follow the Solution Design Report, Section 7.3 (Intake) and Interface I2.
The browser form repeats the simple checks, but these rules are authoritative.
"""

import re

CONSENT_VERSION = "consent-v1"
CONSENT_TEXT = (
    "I agree that the insurance agent may contact me using the details above, "
    "by my preferred contact method, about the topic I entered. I understand this "
    "is a request for contact only and does not schedule a meeting or provide advice."
)

CONTACT_FIELDS = ("name", "email", "phone", "contact_preference", "discussion_topic")
ALLOWED_FIELDS = set(CONTACT_FIELDS) | {
    "consent",
    "consent_version",
    "submission_key",
    "csrf_token",
}
CONTACT_PREFERENCES = ("Email", "Phone")

NAME_MAX = 100
EMAIL_MAX = 254
PHONE_MAX = 30
TOPIC_MAX = 200
PHONE_DIGITS_MIN = 7
PHONE_DIGITS_MAX = 15

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PHONE_CHARS_RE = re.compile(r"^[0-9 +().\-]+$")
_SUBMISSION_KEY_RE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")
_TOPIC_CONTROL_RE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")  # allows \t and \n


def _text(value):
    """Return a stripped string, or None if the value is not a string."""
    if value is None:
        return ""
    if not isinstance(value, str):
        return None
    return value.replace("\r\n", "\n").replace("\r", "\n").strip()


def valid_submission_key(value):
    return isinstance(value, str) and bool(_SUBMISSION_KEY_RE.match(value))


def validate_contact(data):
    """Validate the five contact fields.

    Returns (clean, errors). `clean` holds normalized values for every field
    that is a string; `errors` maps field name to a visitor-facing message.
    """
    clean, errors = {}, {}

    for field in CONTACT_FIELDS:
        value = _text(data.get(field))
        if value is None:
            errors[field] = "Enter text for this field."
        else:
            clean[field] = value

    name = clean.get("name")
    if name is not None and "name" not in errors:
        if not name:
            errors["name"] = "Enter your name."
        elif len(name) > NAME_MAX:
            errors["name"] = f"Name must be {NAME_MAX} characters or fewer."
        elif _CONTROL_RE.search(name):
            errors["name"] = "Name contains characters that are not allowed."

    email = clean.get("email")
    if email is not None and "email" not in errors:
        if not email:
            errors["email"] = "Enter your email address."
        elif len(email) > EMAIL_MAX:
            errors["email"] = f"Email must be {EMAIL_MAX} characters or fewer."
        elif not _EMAIL_RE.match(email):
            errors["email"] = "Enter an email address like name@example.com."

    phone = clean.get("phone")
    if phone is not None and "phone" not in errors:
        digits = sum(ch.isdigit() for ch in phone)
        if not phone:
            errors["phone"] = "Enter your phone number."
        elif len(phone) > PHONE_MAX or not _PHONE_CHARS_RE.match(phone):
            errors["phone"] = (
                "Use digits with optional spaces, +, -, ., or parentheses "
                f"({PHONE_MAX} characters or fewer)."
            )
        elif not PHONE_DIGITS_MIN <= digits <= PHONE_DIGITS_MAX:
            errors["phone"] = (
                f"Phone number must contain {PHONE_DIGITS_MIN} to {PHONE_DIGITS_MAX} digits."
            )

    pref = clean.get("contact_preference")
    if pref is not None and "contact_preference" not in errors:
        if pref not in CONTACT_PREFERENCES:
            errors["contact_preference"] = "Choose Email or Phone."

    topic = clean.get("discussion_topic")
    if topic is not None and "discussion_topic" not in errors:
        if not topic:
            errors["discussion_topic"] = "Enter a brief discussion topic."
        elif len(topic) > TOPIC_MAX:
            errors["discussion_topic"] = f"Topic must be {TOPIC_MAX} characters or fewer."
        elif _TOPIC_CONTROL_RE.search(topic):
            errors["discussion_topic"] = "Topic contains characters that are not allowed."

    return clean, errors


def validate_submission(data, *, is_json):
    """Validate a full I2 submission: contact fields, consent, and submission key.

    Returns (clean, errors). Unexpected fields are rejected so that callers
    cannot supply server-owned values such as lead_id, agent_id, or status.
    """
    clean, errors = validate_contact(data)

    unexpected = sorted(k for k in data.keys() if k not in ALLOWED_FIELDS)
    if unexpected:
        errors["form"] = "Unexpected field(s): " + ", ".join(unexpected)

    consent = data.get("consent")
    consent_given = consent is True if is_json else consent == "true"
    if not consent_given:
        errors["consent"] = "Check the consent box to send your request."

    if data.get("consent_version") != CONSENT_VERSION:
        errors["consent_version"] = (
            "The consent wording has changed. Please review it again before sending."
        )

    key = data.get("submission_key")
    if not valid_submission_key(key):
        errors["submission_key"] = "This request is missing a valid submission key."
    else:
        clean["submission_key"] = key

    clean["consent_version"] = CONSENT_VERSION
    return clean, errors
