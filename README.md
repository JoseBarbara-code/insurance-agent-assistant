# Insurance Agent Client Assistant and Lead Intake System

CEN 4010 (Principles of Software Engineering) Final Project. **Early course prototype**.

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

| Area | Status |
|---|---|
| Project setup (Flask app factory, templates, stylesheet) | Set up; home page served locally |
| Public home page | Static placeholder page describing the intended purpose |
| Other public pages (About, Services, FAQ, Contact) | Not started |
| Chat / FAQ answers, AI integration | Not started |
| Contact intake and consent | Not started |
| Database | Not started |
| Agent login and dashboard | Not started |
| Email notifications | Not started |
| Automated tests | Not started |

No functional requirement (FR-01 to FR-12) is complete. The home page is a first
setup step toward FR-01 only.

## Technology stack

- Python 3.13 with Flask 3.1.3 (pinned in `requirements.txt`)
- HTML, CSS, Jinja2 templates
- Planned later: SQLite, an external AI API, an email provider (each behind a connector module)

## Project structure

```
insurance-agent-assistant/
├── app/
│   ├── __init__.py          # create_app() factory and home route
│   ├── templates/
│   │   ├── base.html        # shared layout
│   │   └── index.html       # home page
│   └── static/css/style.css
├── docs/
│   └── AI_ASSISTANCE.md     # record of AI-assisted work and review
├── reference/               # local course documents (excluded from Git)
├── requirements.txt
├── .gitignore
└── README.md
```

## Prerequisites (Windows)

- Python 3.13, available through the Python Launcher (`py`)
- Git
- VS Code with the Microsoft Python extension (recommended)

Check them in a terminal:

```powershell
py --version
git --version
```

Note: on some Windows machines, typing `python` opens a Microsoft Store prompt instead of
running Python. The commands below use `py` and the virtual environment's own
`python.exe`, so they work either way.

## Setup (Windows PowerShell)

Run these from the project folder.

```powershell
# 1. Create a project-local virtual environment (only needed once)
py -3.13 -m venv .venv

# 2. Install dependencies into the virtual environment
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

These commands call the virtual environment's Python directly, so you do not need to run
`Activate.ps1` and you do not need to change the PowerShell execution policy.

## Run

```powershell
.\.venv\Scripts\python.exe -m flask --app app run --host 127.0.0.1 --port 5000
```

Then open <http://127.0.0.1:5000> in a browser. Press `Ctrl+C` in the terminal to stop the server.

This is Flask's development server, for local use only.

## Test

No automated tests exist yet. They will be added with pytest in a later step.
Manual checks done for this setup step are recorded in
[docs/AI_ASSISTANCE.md](docs/AI_ASSISTANCE.md).

## Data guidance

Use invented (synthetic) data only. Do not enter real names, contact details, or
personal, medical, or financial information. Never commit `.env` files, credentials,
or API keys.

## Known limitations

- Only a static home page exists. All planned capabilities listed above are not implemented.
- No tests, database, authentication, or deployment yet.
- The home page text describes intended behavior. It is not approved insurance content.

## AI assistance

AI tools were used during development. See [docs/AI_ASSISTANCE.md](docs/AI_ASSISTANCE.md)
for what was generated, what was reviewed or changed, and what was verified.

## Repository

GitHub link: *to be added once the remote repository is created.*

## License

To be added.
