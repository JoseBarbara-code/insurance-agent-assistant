# Insurance Agent Client Assistant and Lead Intake System

CEN 4010 (Principles of Software Engineering) Final Project. **Course prototype that uses fictional data only.**

Repository: <https://github.com/JoseBarbara-code/insurance-agent-assistant>

## Purpose

A website that helps a single insurance agent keep a clear record of prospective-client
inquiries. The prototype:

- answers general questions using only its demo FAQ entries (developer-written and awaiting
  agent approval), with a source label on every answer;
- hands quote, eligibility, recommendation, and personal-situation questions to the agent;
- collects contact requests only after the visitor reviews their details and gives explicit consent;
- shows saved requests in a private, login-protected dashboard where the agent records follow-up.

The agent keeps authority over all insurance recommendations and decisions. The architecture
adapts the course's *Conversational Intelligence Agentic AI Pipeline*.

## Current status

| Area | Status |
|---|---|
| Home page | Working. Links to the assistant, FAQ, and contact form |
| FAQ page (`/faq`) | Working. Lists the demo FAQ entries, which await agent approval; works without AI |
| FAQ assistant (`/assistant`, `POST /api/chat`) | Working. AI phrasing runs through a local Ollama model when `OLLAMA_MODEL` is set, or through the Claude API when `ANTHROPIC_API_KEY` is set; otherwise the matching demo FAQ text is shown as written. **One live local-model answer (`qwen3:4b-instruct`) was verified through the app. No live call to the Claude API has been made or verified.** |
| Handoff to the contact form | Working. Quote, eligibility, advice, and personal questions get a fixed reply and a contact link |
| Contact intake (form, review, consent, save) | Working. Saves to SQLite with a `Pending` notification job |
| Agent login/logout | Working. One agent account, created with a CLI command |
| Dashboard | Working. Lists requests with a status filter; the lead detail page records follow-up status changes and keeps the history |
| Email alerts | **Not built.** Notification jobs stay `Pending`, and no email is sent |
| Agent review marking and contact-detail edits | Not built |
| About, Services, Contact-information pages | Not built |
| Rate limiting, retention cleanup | Not built |

Automated tests: **164 pass** (see [Test](#test)). They never call a real model: the AI
path is tested with fake connectors. Live model behavior is recorded separately below.
To set up and start the prototype, see [Run locally](#run-locally).

### Live local-model check (2026-12-05)

This is separate from the automated tests. After the Ollama connector fix, one live check ran
through the Flask app (on a throwaway local server and database), using the setup in
[Optional: local AI model with Ollama](#optional-local-ai-model-with-ollama):

| Item | Result |
|---|---|
| Question | `What happens at an initial consultation?` |
| Model | `qwen3:4b-instruct` (Ollama 0.40.21), recorded as `qwen3:4b-instruct\|faq-prompt-v1` |
| Source | `FAQ-001` v1 |
| `generated_by` | `ai` (page label: "AI-phrased from this source") |
| `check_result` | `ai_passed` |
| Advice question (`Which policy is best for my family?`) | `handoff` / `fixed`; the model was not called |

The check was run by the AI assistant during development, not by the developer. Before the fix,
the developer's own run of the same question gave `ai_unavailable:bad_json` with the FAQ text
fallback. One passing answer shows the path works; it does not show that every local-model
answer is accurate.

### Manual verification (developer, 2026-12-05)

The developer personally ran the prototype locally and verified:

- the FAQ fallback (stored demo FAQ text shown with its source label);
- the handoff of a quote/advice question to the contact form;
- the consent step: after reviewing the details, checking the consent box and submitting
  saved the request successfully;
- recording a follow-up status update in the dashboard;
- that signed-out visitors are redirected from the dashboard to the login page.

That a submission **without** consent saves nothing is verified by the automated tests
(`tests/test_intake.py`, `tests/test_end_to_end.py`), not by the manual check.

**Not demonstrated:** a live call to the Claude API (it remains unverified), and email
delivery (not built). The local-model check is described in the previous section. After this check, the wording of four demo FAQ entries (FAQ-002, FAQ-004,
FAQ-005, FAQ-006, now version 2) was changed to remove promises of a follow-up; the
automated tests were rerun after that change.

## Architecture summary

One Flask application with separate modules (report Section 6, components C1 to C7):

| Component | Module | Role |
|---|---|---|
| C1 Gateway | Flask routes, `app/__init__.py` | Public pages, size limit (16 KB), CSRF on every POST |
| C2 Coordinator | `app/assistant.py` | Screens each question for sensitive details and handoff topics, retrieves FAQ entries, validates AI candidates, falls back to the stored demo FAQ text |
| C3 Retrieval | `app/assistant.py` + `app/faq_entries.json` | Keyword match over **active** FAQ entries only |
| C4 AI connector | `app/ai_connector.py` | Either a local Ollama model (native `/api/chat`, JSON schema in `format`) or the Claude API (official `anthropic` SDK, structured JSON output). Both: 15-second timeout, no tools |
| C5 Authentication | `app/auth.py` | Hashed password, session nonce that logout revokes, 30-minute idle expiry |
| C6 Lead service | `app/lead_service.py` | Lead and job saved in one transaction; status changes with stale-version checks, follow-up events, and audit rows |
| C7 Notification sender | — | Not built |

How a question is answered:

```
question ─► length check ─► sensitive-detail screen ──(match)──► "remove personal details" (no AI call)
                         └► handoff screen ───────────(match)──► fixed handoff + contact link (no AI call)
                         └► retrieve active demo FAQ entries ─(none)─► fixed "no information" reply
                              └► AI configured? ─ no ─► stored demo FAQ text + source label
                                     yes ─► Claude candidate ─► C2 checks: intent, source IDs ⊆ retrieved,
                                            length, no prices/%/"I recommend"/"you qualify"
                                            ├─ pass ─► AI answer + source label
                                            └─ fail, timeout, refusal, error ─► stored demo FAQ text
```

Visitor questions are never stored or logged. Each reply records only non-identifying
metadata (route, source IDs and versions, model and prompt version, check result) in
`response_events`.

## Technology stack

- Python 3.13, Flask 3.1.3, Flask-WTF 1.3.0 (CSRF), python-dotenv 1.2.4
- anthropic 2.17.0 (official Claude SDK, used only when an API key is configured)
- Optional: [Ollama](https://ollama.com) with a local model such as `qwen3:4b-instruct`
  (called over HTTP with the standard library; no extra Python package)
- SQLite (Python standard library `sqlite3`)
- HTML, CSS, Jinja2 templates (no JavaScript required)
- pytest 9.2.0

## Project structure

```
insurance-agent-assistant/
├── app/
│   ├── __init__.py          # create_app() factory, configuration, CSRF, blueprints, CLI commands
│   ├── db.py                # SQLite connection and non-destructive schema initialization
│   ├── schema.sql           # leads, notification_jobs, agents, follow_up_events, lead_audit, response_events
│   ├── validation.py        # intake field rules (report Section 7.3)
│   ├── lead_service.py      # C6: save lead + job; dashboard reads; status changes
│   ├── intake.py            # contact form, review, edit, cancel, POST /api/leads
│   ├── assistant.py         # C2/C3: FAQ assistant, /faq, /assistant, POST /api/chat
│   ├── ai_connector.py      # C4: Ollama and Claude connectors (JSON schema output, timeout)
│   ├── faq_entries.json     # DEMO FAQ entries (not agent-approved)
│   ├── auth.py              # C5: login, logout, login_required, `flask create-agent`
│   ├── dashboard.py         # private dashboard and follow-up status updates
│   ├── demo_data.py         # `flask seed-demo` (three fictional leads)
│   ├── templates/
│   └── static/css/style.css
├── tests/                   # pytest suite (temporary database per test, CSRF enabled)
├── docs/AI_ASSISTANCE.md    # record of AI-assisted work, review, and test results
├── reference/               # local course documents (excluded from Git)
├── LICENSE                  # MIT License
├── CONTRIBUTING.md          # how to propose changes, data and secret rules, test expectations
├── .env.example             # configuration template with placeholders only
├── requirements.txt         # runtime dependencies (pinned)
├── requirements-dev.txt     # runtime + test dependencies (pinned)
└── pytest.ini
```

## Run locally

These steps set up and start the prototype on Windows with PowerShell. Use fictional data only.

### Prerequisites (Windows)

- Python 3.13, available through the Python Launcher (`py`)
- Git
- VS Code with the Microsoft Python extension (recommended)

```powershell
py --version
git --version
```

The commands below use `py` and the virtual environment's own `python.exe`, so they work
even where typing `python` opens a Microsoft Store prompt, and they do not require
`Activate.ps1` or any PowerShell execution-policy change.

### Setup (Windows PowerShell)

Run these from the project folder.

```powershell
# 1. Create a project-local virtual environment (only needed once)
py -3.13 -m venv .venv

# 2. Install runtime and test dependencies into .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt

# 3. Create your local configuration file from the template (only needed once)
Copy-Item .env.example .env

# 4. Generate a random secret key, then paste it into .env as the SECRET_KEY value
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"

# 5. Create the agent account. You are prompted for the password (hidden, typed twice,
#    at least 12 characters). Running it again with the same login resets the password.
.\.venv\Scripts\python.exe -m flask --app app create-agent --login demo-agent

# 6. Optional: add three fictional demo leads (safe to run more than once)
.\.venv\Scripts\python.exe -m flask --app app seed-demo
```

`.env` is ignored by Git. Never commit it. The app refuses to start without `SECRET_KEY`.

### Configuration

| Variable | Required | Meaning |
|---|---|---|
| `SECRET_KEY` | Yes | Signs the session cookie and CSRF tokens |
| `DATABASE_PATH` | No | SQLite file. Default: `instance/leads.sqlite3` (ignored by Git, outside `static/`) |
| `SESSION_COOKIE_SECURE` | No | Set to `1` only when the site is served over HTTPS |
| `ANTHROPIC_API_KEY` | No | Turns on AI phrasing in the assistant. Without it, the stored demo FAQ text is shown as written |
| `ANTHROPIC_MODEL` | No | Claude model ID. Default: `claude-opus-5-5` |
| `OLLAMA_MODEL` | No | Local Ollama model, for example `qwen3:4b-instruct`. When set, it is used instead of Claude |
| `OLLAMA_URL` | No | Ollama server. Default: `http://127.0.0.1:11434` |

The database file and its tables are created automatically on startup if they are missing.
Initialization uses `CREATE TABLE IF NOT EXISTS`, so it never deletes existing tables or rows;
an existing database from the earlier intake-only version simply gains the new tables.

### Optional: local AI model with Ollama

The assistant can phrase answers with a local model instead of the Claude API, so no API key
is needed. With [Ollama](https://ollama.com) installed and running:

```powershell
# 1. Download the model (only needed once)
ollama pull qwen3:4b-instruct
```

2. Add this line to your `.env`:

   ```
   OLLAMA_MODEL=qwen3:4b-instruct
   ```

3. Start (or restart) the server as shown below. The `/assistant` page now says
   "Answers are phrased by an AI model".
4. Ask `What happens at an initial consultation?`. A model answer shows
   "AI-phrased from this source" with `FAQ-001 v1`. If the page shows "FAQ text as written",
   the model was not used or its answer was rejected; the server console prints the reason
   code, and the newest `response_events` row records it (see [FAQ assistant](#faq-assistant)).

The app calls Ollama's native `/api/chat` endpoint with `stream: false` and a JSON schema in
`format`, so the reply must contain exactly `intent`, `answer`, and `source_ids`. The same
source checks, advice handoff, and FAQ fallback apply as for Claude. The timeout is 15 seconds.

### Start the server

```powershell
.\.venv\Scripts\python.exe -m flask --app app run --host 127.0.0.1 --port 5000
```

Open <http://127.0.0.1:5000>. Press `Ctrl+C` to stop. Flask reads `.env` automatically because
python-dotenv is installed. This is Flask's development server, for local use only.

### Demonstration path

1. **Ask a question** → type *What happens at an initial consultation?* The answer shows
   `Source: FAQ-001 v1`.
2. Ask *Which policy is best for my family?* You get a fixed handoff reply and an
   **Ask the agent to contact me** button.
3. Fill in the contact form with fictional details → **Review my details** → press
   **Send request** without ticking consent (blocked, nothing saved) → tick consent → send.
4. **Agent login** with the account from setup step 5 → **Dashboard** shows the request
   (and the seeded demo leads, if you ran step 6).
5. Open the request → choose **Contacted**, add a brief note → **Save follow-up**.
   The history lists the event.
6. **Log out** → opening `/dashboard` now redirects to the login page.

## Test

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Each test uses its own temporary SQLite database, so tests never touch `instance/leads.sqlite3`.
CSRF protection stays enabled. No real model is called: tests force `ANTHROPIC_API_KEY` and
`OLLAMA_MODEL` off and use fake connectors (a fake SDK client for Claude, a faked HTTP call
for Ollama), so the suite passes without Ollama running or an API key.

| File | Covers |
|---|---|
| `tests/test_intake.py` | Contact form, review, consent, validation, CSRF, retries, rollback, privacy (69 tests, unchanged) |
| `tests/test_assistant.py` | Answer routes, handoff and sensitive-detail screens (no AI call), inactive source never used, AI candidate checks, AI failure fallback, Claude and Ollama connector request/response handling |
| `tests/test_agent_dashboard.py` | Signed-out access denied, login/logout, replayed cookie after logout, password hashing, status transitions, stale edits (409), CLI commands |
| `tests/test_end_to_end.py` | The demonstration path above, including the missing-consent attempt |

## Contact intake workflow

1. **Form** (`GET /contact`): name, email, phone, preferred contact method (Email or Phone),
   and a brief discussion topic.
2. **Review** (`POST /contact/review`): the server validates the fields and shows them back.
   Nothing is saved. The visitor can **Edit details** or **Cancel**.
3. **Consent and send** (`POST /api/leads`): an initially unchecked consent checkbox is required.
   One lead (`New`, `Unreviewed`) and one `Pending` notification job are saved in a single
   database transaction.

Between steps, the visitor's details travel only in POST form bodies. They are not stored on
the server, placed in URLs, written to logs, or kept in the session cookie.

### Validation rules (report Section 7.3)

| Field | Rule |
|---|---|
| `name` | 1 to 100 characters |
| `email` | At most 254 characters, basic `name@domain.tld` syntax |
| `phone` | 7 to 15 digits; spaces, `+`, `-`, `.`, `(`, `)` allowed; at most 30 characters |
| `contact_preference` | Exactly `Email` or `Phone` |
| `discussion_topic` | 1 to 200 characters |

Leading and trailing spaces are removed. Validation does not verify that a visitor owns the
email address or phone number.

### API: `POST /api/leads` (Interface I2)

Requires the session cookie and a CSRF token (form field `csrf_token`, or the `X-CSRFToken`
header for JSON). JSON body:

```json
{
  "name": "Test Visitor",
  "email": "test.visitor@example.com",
  "phone": "(555) 010-0199",
  "contact_preference": "Email",
  "discussion_topic": "What to expect at an initial consultation",
  "consent": true,
  "consent_version": "consent-v1",
  "submission_key": "16-to-64-characters-A-Za-z0-9_-"
}
```

| Response | When |
|---|---|
| `201 {"lead_id": n, "saved": true}` | New lead and job committed |
| `200 {"lead_id": n, "saved": true}` | Same `submission_key` and same content: existing lead returned, nothing duplicated |
| `400 {"saved": false, "errors": {...}}` | Invalid field, missing consent, wrong consent version, invalid key, or unexpected field |
| `400 {"saved": false, "error": "csrf_failed"}` | Missing or invalid CSRF token |
| `409 {"saved": false, "error": "submission_key_conflict"}` | Same `submission_key` with different content |
| `413` | Request body larger than 16 KB |
| `503 {"saved": false, "error": "save_failed"}` | Database failure; the transaction was rolled back. Retry with the same key. |

There is no public endpoint for listing leads. `GET /api/leads` returns `405`. The agent reads
leads only through the signed-in dashboard (HTML).

## FAQ assistant

### API: `POST /api/chat` (Interface I1)

Requires the session cookie and the `X-CSRFToken` header. Body: `{"message": "..."}`
(1 to 1,000 characters; any other field is rejected with `400`). Response `200`:

```json
{
  "route": "faq_answer",
  "answer": "An initial consultation is a conversation with the agent ...",
  "source_refs": [{"source_id": "FAQ-001", "version": 1, "title": "What happens at an initial consultation?"}],
  "offer_contact": false,
  "generated_by": "approved_text"
}
```

| `route` | When | AI called? |
|---|---|---|
| `faq_answer` | An active FAQ entry matches | Only if configured |
| `handoff` | Quote, price, eligibility, recommendation, or "my policy/plan/coverage" question, or the AI classified it as one | No (screen) / yes (AI intent) |
| `sensitive_blocked` | Email address, phone or ID-style number, SSN, account number, or health-detail wording | No |
| `unsupported` | Insurance-related question with no matching entry | No |
| `scope_reminder` | Unrelated question | No |

`generated_by` is `ai` (validated AI phrasing), `approved_text` (the stored demo FAQ text,
shown as written), or `fixed` (a fixed reply). The value name `approved_text` anticipates
agent approval; the current entries are demo FAQs awaiting that approval. An AI timeout (15 s),
provider error, refusal, or rejected candidate returns `200` with `approved_text`; the design
report's `503` is not used because a source-labelled answer is still available.

To tell a live model answer from the fallback, check `generated_by` (`ai` vs `approved_text`;
the page shows "AI-phrased from this source" vs "FAQ text as written"), then the newest
`response_events` row: `check_result` is `ai_passed` for a validated model answer,
`ai_not_configured` when neither `OLLAMA_MODEL` nor an API key was loaded, `ai_unavailable:<reason>` or
`ai_rejected:<reason>` for a fallback. The server console also prints a warning with only the
reason code when a fallback happens.

### FAQ content

`app/faq_entries.json` holds six active **demo FAQ entries awaiting agent approval** and one inactive entry (`FAQ-099`, used to
test that inactive sources are never returned). The developer wrote the entries. **The agent has
not approved them.** Before real use, the agent must approve the wording, the approval must be
recorded in `approval_record`, and `version` must be incremented (NFR-09).

## Agent dashboard

| Route | Purpose |
|---|---|
| `GET /login`, `POST /login` | Sign in. Failures return `401` with one generic message |
| `POST /logout` | Sign out and rotate the session nonce, so copies of the old cookie stop working |
| `GET /dashboard[?status=New\|Contacted\|Follow-Up\|Closed]` | Saved requests, newest first, with review and alert status |
| `GET /dashboard/leads/<id>` | Details, consent record, and follow-up history |
| `POST /dashboard/leads/<id>/status` | Record a follow-up (status, channel, optional note, reason when required) |

Signed-out requests to any dashboard route redirect to `/login` and return no lead data.
Dashboard responses are sent with `Cache-Control: no-store`.

Status changes follow report Table 13: New → Contacted / Follow-Up / Closed;
Contacted → Follow-Up / Closed; Follow-Up → Contacted / Closed. Reopening Closed → Follow-Up
or correcting back to New requires a reason. Keeping the same status requires a note.
Each change increments `row_version` and writes one follow-up event and one audit row in a
single transaction. A form submitted with an outdated `row_version` gets `409`, and nothing
is saved. Status changes do not change `review_status`.

## Data guidance

Use invented (fictional) data only, for example `example.com` addresses and `555` phone numbers.
Do not enter real names, contact details, or personal, medical, or financial information.
Never commit `.env` files, credentials, API keys, or database files.

## Known limitations

- **AI phrasing has not been verified against the live Claude API.** The Claude connector is
  covered only by tests with a fake SDK client. The local Ollama path has one verified live
  answer (`qwen3:4b-instruct`); answer quality over many questions has not been evaluated.
- The FAQ entries are developer-written demo FAQs awaiting agent approval.
- No email is sent. Notification jobs stay `Pending`, and the dashboard says so.
- The agent cannot yet mark a lead Reviewed or edit contact details (FR-09 is partial).
- There is no JSON dashboard API (I4 `GET /api/leads`, I5 `PATCH /api/leads/{id}`); the dashboard
  uses HTML forms. `agent_id` on leads stays empty because there is a single agent.
- No login rate limiting and no chat rate limiting.
- The handoff and sensitive-detail screens are keyword and pattern based. They catch the tested
  prompts, not every possible wording. Retrieval is keyword matching, not semantic search.
- The assistant answers one question at a time; it keeps no conversation history.
- No retention cleanup for leads, events, or response metadata.
- On Windows, `create-agent` must be run in an interactive terminal; the hidden password prompt
  does not read piped input.
- Layout at 375 px and 1440 px, keyboard-only use, and accessibility have not been measured.
- The consent wording (`consent-v1`) is a developer draft that the agent has not approved.

## AI assistance

AI tools were used during development. See [docs/AI_ASSISTANCE.md](docs/AI_ASSISTANCE.md)
for what was generated, what was reviewed or changed, and what was verified.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

The project code is released under the MIT License. See [LICENSE](LICENSE).
