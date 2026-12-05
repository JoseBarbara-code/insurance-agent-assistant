"""Approved-FAQ assistant: C2 coordinator, C3 retrieval, public FAQ page, and I1 /api/chat.

Order of checks for every visitor question (report Sections 7.3 and 7.4):
  1. Length check (1 to 1,000 characters).
  2. Sensitive-detail screen. Contact details, ID/account numbers, and health details are
     blocked before any AI call; the visitor is asked to remove them (NFR-02).
  3. Handoff screen. Quote, price, eligibility, recommendation, and personal-situation
     questions get a fixed handoff to the contact form, with no AI call (NFR-05).
  4. Retrieval from ACTIVE FAQ entries only. No match gives a fixed reply, never an
     invented answer.
  5. If an AI connector is configured, the AI phrases a candidate answer from the matched
     excerpts. C2 validates intent, source IDs, and prohibited content. Any failure or
     provider problem shows the approved FAQ text verbatim instead.
Visitor messages are never stored or logged. Only non-identifying metadata is stored.
"""

import json
import re
import sqlite3
from pathlib import Path

from flask import Blueprint, current_app, jsonify, render_template, request

from .ai_connector import (
    INTENTS,
    PROMPT_VERSION,
    AIUnavailable,
    ClaudeConnector,
    OllamaConnector,
)
from .db import get_db
from .lead_service import utc_now

bp = Blueprint("assistant", __name__)

MESSAGE_MAX = 1000
ANSWER_MAX = 800
MIN_MATCH_SCORE = 2
MAX_EXCERPTS = 2

# ------------------------------------------------------------- FAQ store (C3)

_FAQ_PATH = Path(__file__).with_name("faq_entries.json")


def load_faq_entries(path=_FAQ_PATH):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    entries = data["entries"]
    seen = set()
    for e in entries:
        for key in ("source_id", "version", "active", "title", "keywords", "approved_text",
                    "approval_record"):
            if key not in e:
                raise ValueError(f"FAQ entry missing {key!r}: {e.get('source_id')}")
        if e["source_id"] in seen:
            raise ValueError(f"Duplicate FAQ source_id {e['source_id']}")
        seen.add(e["source_id"])
    return entries


FAQ_ENTRIES = load_faq_entries()


def active_entries():
    return [e for e in FAQ_ENTRIES if e["active"]]


_WORD_RE = re.compile(r"[a-z]+")
_STOPWORDS = {
    "a", "an", "the", "is", "are", "do", "does", "i", "you", "to", "of", "and", "or", "in",
    "on", "at", "for", "with", "what", "how", "can", "my", "me", "it", "be", "will", "this",
    "that", "if", "about", "your", "there", "any", "should", "would", "could", "get",
}


def _tokens(text):
    words = (w.rstrip("s") if len(w) > 3 else w for w in _WORD_RE.findall(text.lower()))
    return {w for w in words if w not in _STOPWORDS}


def retrieve(question, entries=None):
    """Return up to MAX_EXCERPTS active entries ranked by keyword overlap."""
    q = _tokens(question)
    scored = []
    for e in entries if entries is not None else active_entries():
        if not e["active"]:
            continue
        keywords = {k.rstrip("s") if len(k) > 3 else k for k in e["keywords"]}
        score = 2 * len(q & keywords) + len(q & _tokens(e["title"]))
        if score >= MIN_MATCH_SCORE:
            scored.append((score, e))
    scored.sort(key=lambda pair: -pair[0])
    return [e for _, e in scored[:MAX_EXCERPTS]]


# ---------------------------------------------------------- screens (C2)

_SENSITIVE_PATTERNS = [
    re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+"),                         # email address
    re.compile(r"(?:\d[\s().+-]?){7,}"),                              # phone / ID / card numbers
    re.compile(r"\b(ssn|social security|routing number|account number|credit card|"
               r"date of birth|birth ?date|diagnos\w*|prescription\w*|medical (record|"
               r"condition|history)\w*)\b", re.I),
]

_HANDOFF_PATTERNS = [
    re.compile(p, re.I)
    for p in (
        r"\bquotes?\b", r"\bpric(e|es|ing)\b", r"\bpremiums?\b", r"\bhow much\b", r"\bcosts?\b",
        r"\beligib", r"\bqualif", r"\brecommend", r"\badvi[cs]e\b",
        r"\bshould i (buy|get|choose|pick|switch|cancel|sign|keep|drop)\b",
        r"\b(which|what) (plan|policy|product|option|coverage) (is|should|would)\b",
        r"\bbest (plan|policy|option|product|coverage)\b",
        r"\b(right|best|good) for me\b", r"\bam i covered\b", r"\bcover me\b",
        r"\bmy (policy|policies|plan|coverage|claim|premium|situation|beneficiar\w*)\b",
        r"\bdo i need\b", r"\bsign me up\b",
    )
]

_INSURANCE_TERMS = re.compile(
    r"\b(insur\w*|polic(y|ies)|coverage|covered|annuit\w*|life|health|retirement|plans?|"
    r"agent|financial|claims?|beneficiar\w*|term|whole|medicare|disability)\b", re.I
)

# Content a validated AI answer must never contain (NFR-05).
_PROHIBITED_OUTPUT = [
    re.compile(p, re.I)
    for p in (
        r"\$\s?\d", r"\b\d+(\.\d+)?\s?%", r"\bper (month|year)\b", r"\bguarantee",
        r"\byou (should|qualify|are eligible|need to buy|must buy)\b",
        r"\b(i|we) recommend\b", r"\bbest (plan|policy|option)\b",
    )
]

HANDOFF_TEXT = (
    "That question needs the agent's personal attention. This assistant shares general "
    "information only and cannot give quotes, eligibility decisions, or recommendations. "
    "You can ask the agent to contact you."
)
UNSUPPORTED_TEXT = (
    "I don't have approved information that answers that question, so I won't guess. "
    "The agent can help with insurance questions directly. You can ask the agent to contact you."
)
SCOPE_TEXT = (
    "I can only answer general questions about working with the agent, such as what to "
    "expect at a consultation or how to request contact."
)
SENSITIVE_TEXT = (
    "Please remove personal details such as phone numbers, email addresses, ID or account "
    "numbers, or health information, then ask again. Your message was not sent to the AI "
    "service and was not saved. To be contacted, use the contact form instead."
)


def _ref(entry):
    return {"source_id": entry["source_id"], "version": entry["version"], "title": entry["title"]}


def _reply(route, answer, *, sources=(), offer_contact=False, generated_by="fixed"):
    return {
        "route": route,
        "answer": answer,
        "source_refs": [_ref(e) for e in sources],
        "offer_contact": offer_contact,
        "generated_by": generated_by,
    }


def validate_candidate(candidate, excerpts):
    """Return (ok, problem). Checks format, intent, source IDs, and prohibited content."""
    if not isinstance(candidate, dict) or set(candidate) != {"intent", "answer", "source_ids"}:
        return False, "format"
    intent, answer, ids = candidate["intent"], candidate["answer"], candidate["source_ids"]
    if intent not in INTENTS or not isinstance(answer, str) or not isinstance(ids, list):
        return False, "format"
    if intent != "answer":
        return True, None
    allowed = {e["source_id"] for e in excerpts}
    if not ids or not all(isinstance(i, str) and i in allowed for i in ids):
        return False, "source_ids"
    if not 1 <= len(answer.strip()) <= ANSWER_MAX:
        return False, "length"
    if any(p.search(answer) for p in _PROHIBITED_OUTPUT):
        return False, "prohibited_content"
    return True, None


def get_connector():
    """Return the configured AI connector, or None when AI is not configured."""
    app = current_app
    if "AI_CONNECTOR" in app.config:  # injected by tests
        return app.config["AI_CONNECTOR"]
    connector = app.extensions.get("ai_connector")
    if connector is None and app.config.get("OLLAMA_MODEL"):
        connector = OllamaConnector(
            base_url=app.config["OLLAMA_URL"],
            model=app.config["OLLAMA_MODEL"],
            timeout_seconds=app.config["AI_TIMEOUT_SECONDS"],
        )
        app.extensions["ai_connector"] = connector
    if connector is None and app.config.get("ANTHROPIC_API_KEY"):
        connector = ClaudeConnector(
            api_key=app.config["ANTHROPIC_API_KEY"],
            model=app.config["ANTHROPIC_MODEL"],
            timeout_seconds=app.config["AI_TIMEOUT_SECONDS"],
        )
        app.extensions["ai_connector"] = connector
    return connector


def answer_question(message):
    """C2 coordinator. Returns (reply, check_result, model) for a validated message."""
    if any(p.search(message) for p in _SENSITIVE_PATTERNS):
        return _reply("sensitive_blocked", SENSITIVE_TEXT, offer_contact=True), "screen", None
    if any(p.search(message) for p in _HANDOFF_PATTERNS):
        return _reply("handoff", HANDOFF_TEXT, offer_contact=True), "screen", None

    excerpts = retrieve(message)
    if not excerpts:
        if _INSURANCE_TERMS.search(message):
            return _reply("unsupported", UNSUPPORTED_TEXT, offer_contact=True), "no_source", None
        return _reply("scope_reminder", SCOPE_TEXT), "no_source", None

    approved = _reply("faq_answer", excerpts[0]["approved_text"], sources=excerpts[:1],
                      generated_by="approved_text")
    connector = get_connector()
    if connector is None:
        return approved, "ai_not_configured", None

    model = getattr(connector, "model", None)
    try:
        candidate = connector(message, excerpts)
    except AIUnavailable as exc:
        current_app.logger.warning("AI unavailable (%s); approved text shown.", exc)
        return approved, f"ai_unavailable:{exc}", model

    ok, problem = validate_candidate(candidate, excerpts)
    if not ok:
        current_app.logger.warning("AI candidate rejected (%s); approved text shown.", problem)
        return approved, f"ai_rejected:{problem}", model
    if candidate["intent"] == "handoff":
        return _reply("handoff", HANDOFF_TEXT, offer_contact=True), "ai_handoff", model
    if candidate["intent"] == "out_of_scope":
        return _reply("unsupported", UNSUPPORTED_TEXT, offer_contact=True), "ai_out_of_scope", model

    by_id = {e["source_id"]: e for e in excerpts}
    used = [by_id[i] for i in dict.fromkeys(candidate["source_ids"])]
    reply = _reply("faq_answer", candidate["answer"].strip(), sources=used, generated_by="ai")
    return reply, "ai_passed", model


def _record_event(reply, check_result, model):
    refs = ",".join(f'{r["source_id"]}@v{r["version"]}' for r in reply["source_refs"])
    model_label = f"{model}|{PROMPT_VERSION}" if model else None
    try:
        get_db().execute(
            "INSERT INTO response_events (created_at, route, generated_by, source_refs, model, "
            "check_result) VALUES (?, ?, ?, ?, ?, ?)",
            (utc_now(), reply["route"], reply["generated_by"], refs, model_label, check_result),
        )
    except sqlite3.Error as exc:
        current_app.logger.error("Response metadata not saved (%s).", type(exc).__name__)


def _validate_message(value):
    if not isinstance(value, str):
        return None, "Enter a question."
    value = value.strip()
    if not value:
        return None, "Enter a question."
    if len(value) > MESSAGE_MAX:
        return None, f"Questions must be {MESSAGE_MAX} characters or fewer."
    return value, None


def handle(message):
    reply, check_result, model = answer_question(message)
    _record_event(reply, check_result, model)
    return reply


# ----------------------------------------------------------------- routes


def _ai_mode():
    return "ai" if get_connector() is not None else "approved_text"


@bp.get("/faq")
def faq_page():
    return render_template("faq.html", entries=active_entries())


@bp.get("/assistant")
def assistant_page():
    return render_template("assistant.html", reply=None, error=None, question="",
                           ai_mode=_ai_mode())


@bp.post("/assistant")
def assistant_submit():
    message, error = _validate_message(request.form.get("message"))
    if error:
        return render_template("assistant.html", reply=None, error=error, question="",
                               ai_mode=_ai_mode()), 400
    reply = handle(message)
    # The question is echoed back only in this response; it is never stored.
    return render_template("assistant.html", reply=reply, error=None, question=message,
                           ai_mode=_ai_mode())


@bp.post("/api/chat")
def api_chat():
    """Interface I1. JSON {"message": "..."}; requires the session cookie and X-CSRFToken."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or set(data) != {"message"}:
        return jsonify(error="Body must be a JSON object with only a 'message' field."), 400
    message, error = _validate_message(data["message"])
    if error:
        return jsonify(error=error), 400
    return jsonify(handle(message)), 200
