# Insurance Agent Client Assistant and Lead Intake System

CEN 4010 (Principles of Software Engineering) Final Project. **Early course prototype**.

Repository: <https://github.com/JoseBarbara-code/insurance-agent-assistant>

## Purpose

A planned website that helps a single insurance agent keep a clear record of
prospective-client inquiries. The intended design:

- answers general questions using only agent-approved FAQ content, with source labels;
- hands personal, quote, eligibility, and advice questions to the agent;
- collects contact requests only after the visitor reviews their details and gives explicit consent;
- alerts the agent by email and shows leads in a private dashboard for review and follow-up.

The agent keeps authority over all insurance recommendations and decisions.
The architecture adapts the course's *Conversational Intelligence Agentic AI Pipeline*.

## Current status

No functional requirement (FR-01 to FR-12) is complete. Work so far is partial progress:

| Area | Status |
|---|---|
| Public home page | Static placeholder page with a "Request contact" link |
| Contact intake (form, review, consent, save) | **Implemented; 69 automated tests pass; developer reported a successful browser walkthrough. Width, keyboard, and accessibility checks are still pending.** |
| Notification job for each new lead | A `Pending` job row is created with each lead. **No email is sent yet.** |
| Other public pages (About, Services, FAQ, Contact information) | Not started |
| Chat / FAQ answers, AI integration | Not started |
| Agent login and dashboard | Not started |
| Email delivery and retries | Not started |
| Retention cleanup, rate limiting | Not started |

## Technology stack

- Python 3.13, Flask 3.1.3, Flask-WTF 1.3.0 (CSRF protection), python-dotenv 1.2.4
- SQLite (Python standard library `sqlite3`)
- HTML, CSS, Jinja2 templates
- pytest 9.2.0 for tests
- Planned later: an external AI API and an email provider, each behind a connector module

## Project structure

```
insurance-agent-assistant/
├── app/
│   ├── __init__.py          # create_app() factory, configuration, CSRF, home route
│   ├── db.py                # SQLite connection and non-destructive schema initialization
│   ├── schema.sql           # leads and notification_jobs tables
│   ├── validation.py        # intake field rules (report Section 7.3)
│   ├── lead_service.py      # C6 lead service: lead + job in one transaction
│   ├── intake.py            # contact form, review, edit, cancel, POST /api/leads
│   ├── templates/           # base, home, contact, review, submitted, message pages
│   └── static/css/style.css
├── tests/                   # pytest suite (temporary database per test)
├── docs/AI_ASSISTANCE.md    # record of AI-assisted work, review, and test results
├── reference/               # local course documents (excluded from Git)
├── .env.example             # configuration template with placeholders only
├── requirements.txt         # runtime dependencies (pinned)
├── requirements-dev.txt     # runtime + test dependencies (pinned)
└── pytest.ini
```

## Prerequisites (Windows)

- Python 3.13, available through the Python Launcher (`py`)
- Git
- VS Code with the Microsoft Python extension (recommended)

```powershell
py --version
git --version
```

On some Windows machines, typing `python` opens a Microsoft Store prompt. The commands below
use `py` and the virtual environment's own `python.exe`, so they work either way, and they do
not require `Activate.ps1` or any PowerShell execution-policy change.

## Setup (Windows PowerShell)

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
```

`.env` is ignored by Git. Never commit it. The app refuses to start without `SECRET_KEY`.

### Configuration

| Variable | Required | Meaning |
|---|---|---|
| `SECRET_KEY` | Yes | Signs the session cookie and CSRF tokens |
| `DATABASE_PATH` | No | SQLite file. Default: `instance/leads.sqlite3` (ignored by Git, outside `static/`) |
| `SESSION_COOKIE_SECURE` | No | Set to `1` only when the site is served over HTTPS |

The database file and its tables are created automatically on startup if they are missing.
Initialization never deletes existing tables or rows.

## Run

```powershell
.\.venv\Scripts\python.exe -m flask --app app run --host 127.0.0.1 --port 5000
```

Open <http://127.0.0.1:5000> and choose **Request contact**. Press `Ctrl+C` to stop.
Flask reads `.env` automatically because python-dotenv is installed.
This is Flask's development server, for local use only.

## Test

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Each test creates its own temporary SQLite database, so tests never touch
`instance/leads.sqlite3`. CSRF protection stays enabled during tests.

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

There is no public endpoint for listing leads. `GET /api/leads` returns `405`.

## Data guidance

Use invented (fictional) data only, for example `example.com` addresses and `555` phone numbers.
Do not enter real names, contact details, or personal, medical, or financial information.
Never commit `.env` files, credentials, API keys, or database files.

## Known limitations

- Only the home page and contact intake exist. Chat, FAQ, other public pages, login,
  dashboard, email delivery, rate limiting, and retention cleanup are not implemented.
- Notification jobs stay `Pending` because no sender exists yet. No email is sent.
- `agent_id` on saved leads is empty until the agent account is added with authentication.
- The topic field asks visitors not to include sensitive details, but the server does not
  detect sensitive content.
- A basic browser walkthrough was done. Measured checks at 375 px and 1440 px widths,
  keyboard-only checks, and an accessibility audit are still pending.
- The consent wording (`consent-v1`) is a developer draft that the agent has not approved.

## AI assistance

AI tools were used during development. See [docs/AI_ASSISTANCE.md](docs/AI_ASSISTANCE.md)
for what was generated, what was reviewed or changed, and what was verified.

## License

To be added.
