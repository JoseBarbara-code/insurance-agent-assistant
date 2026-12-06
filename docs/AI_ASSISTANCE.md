# AI Assistance Log

This file records material AI assistance on the project, how outputs were reviewed or
corrected, and which checks were actually performed. AI output is treated as a
candidate. The developer remains responsible for the code, design decisions, and evidence.


## My role and review

I used Claude Code to help write the code and tests, and Copilot to review the changes. I reviewed parts of the code and ran the project myself. In my browser, I submitted a fictional contact request, found it in the agent dashboard, changed its status to Contacted, and checked that opening the dashboard after logout took me back to the login page.

I also checked whether the FAQ assistant was actually using the local model. My first attempt showed “FAQ text as written.” After the Ollama fix, I asked the same question and saw “AI-phrased from this source.” The entries below distinguish what I checked myself from what the tools tested.

---

## Entry 1: Initial project setup and home page (2026-11-22)

**Tool:** Claude Code (Anthropic), running in VS Code on Windows 11.

**Developer request:** Set up a basic Flask project with a home page only. Keep the four
input PDFs in `reference/` and exclude that folder from Git. Create a project-local `.venv`
without global installs or execution-policy changes. Initialize Git without staging,
committing, or adding a remote.

### What the AI did

1. Read the four input documents: the Assignment 2 Solution Design Report, the Final Project
   instructions, the Grading Criteria, and the Guide to Canonical Architectures. It then
   summarized the deliverables and the proposed stack (Python/Flask, SQLite, HTML/CSS/JS).
2. Checked installed tools. Python 3.13.17 (through `py`), Git 2.56.1, and VS Code 1.147.0
   were present. The `python` command was only the Microsoft Store alias, and the VS Code
   Python extension was not installed.
3. Moved the four PDFs into `reference/`. It recorded SHA-256 checksums before the move and
   checked them after; all four matched, so the contents were unchanged.
4. Created `.venv` with `py -3.13 -m venv .venv` and installed Flask with
   `.\.venv\Scripts\python.exe -m pip install flask`. This installed Flask 3.1.3, Werkzeug 3.1.9,
   Jinja2 3.1.6, MarkupSafe 3.0.4, itsdangerous 2.2.0, click 8.5.1, and blinker 1.9.0.
5. Generated `app/__init__.py`, `app/templates/base.html`, `app/templates/index.html`,
   `app/static/css/style.css`, `requirements.txt`, `.gitignore`, `README.md`, and this file.
6. Ran `git init` in the project folder only.

### Review decisions and corrections

| Item | Decision or correction |
|---|---|
| Request text said `app/init.py` | Interpreted as `app/__init__.py`, the Python package file that `flask --app app` needs. |
| Request text said `..venv\Scripts\python.exe` | Interpreted as `.\.venv\Scripts\python.exe` (relative to the project folder). |
| Earlier AI setup advice suggested `Activate.ps1` and, if blocked, `Set-ExecutionPolicy` | Dropped. The developer asked not to change execution policies. The README calls `.\.venv\Scripts\python.exe` directly, so activation is not needed. |
| Earlier AI advice suggested adding pytest and python-dotenv now | Deferred. This step is limited to Flask and a home page. `requirements.txt` pins only `Flask==3.1.3`, the version actually installed. |
| Home page content | Kept to the purpose stated in the Assignment 2 report. No agent biography, company name, or insurance content was invented. Every capability is labeled **Planned**, and a banner marks the page as an early course prototype. |
| Privacy | The README and page do not name the company, do not describe the developer's relationship to the agent, and do not include personal email addresses. |
| Course PDFs | Kept local in `reference/` and excluded from Git, because course handouts are not the developer's to publish. |
| Requirement status | No requirement is marked complete. The home page is a setup step toward FR-01 only. |

### Checks actually performed (2026-11-22)

The server was started with
`.\.venv\Scripts\python.exe -m flask --app app run --host 127.0.0.1 --port 5000`,
and the following requests were made with `curl`:

| Check | Observed result |
|---|---|
| Server start | Log showed `Running on http://127.0.0.1:5000`, `Debug mode: off` |
| `GET /` | HTTP 200, `text/html; charset=utf-8`, 2,756 bytes |
| Page contents | `<title>` and `<h1>` both read "Insurance Agent Client Assistant"; stylesheet link `/static/css/style.css` present |
| `GET /static/css/style.css` | HTTP 200, `text/css; charset=utf-8`, 2,387 bytes |
| `GET /does-not-exist` | HTTP 404 |

The server was then stopped.

After `git init`, `git status --ignored` listed `reference/`, `.venv/`, and `app/__pycache__/`
as ignored. Running `git check-ignore -v` on sample paths confirmed rules for `.env`,
`__pycache__/`, `.pytest_cache/`, `*.db`, `*.sqlite3`, and `*.log`. Nothing was staged or
committed, and global Git settings were not changed.

**Not yet checked:** visual appearance in a browser, layout at 375 px and 1440 px widths,
keyboard navigation, and automated tests (none exist yet).

### Developer review

- [ ] Developer opened the page in a browser and reviewed the wording
- [ ] Developer reviewed the generated code and `.gitignore`
- [ ] Changes staged and committed by the developer

---

## Entry 2: Environment-file ignore rules (2026-11-22)

**Tool:** Claude Code (Anthropic). Claude applied the environment-file ignore rules suggested
during Copilot's review.

### Change

In `.gitignore`, under "Secrets and local configuration", the existing `.env` rule was kept
and these lines were added:

```
.env.*
!.env.example
```

The `!.env.example` exception allows a future sanitized example file with placeholders
only. No `.env`, `.env.example`, secret, or configuration file was created. Certificate or
key-file exclusions were not added because the project does not use them yet. All other
existing rules were preserved unchanged.

### Checks actually performed

`git check-ignore -v --no-index` was run on sample paths. None of these files exist, and
none were created.

| Sample path | Result | Matching rule |
|---|---|---|
| `.env` | Ignored | `.env` |
| `.env.local`, `.env.production`, `.env.development.local` | Ignored | `.env.*` |
| `app/.env` | Ignored | `.env` |
| `app/.env.test` | Ignored | `.env.*` |
| `.env.example`, `app/.env.example` | Not ignored | `!.env.example` |

Earlier rules were re-checked and still matched: `reference/`, `.venv/`, `__pycache__/`,
`.pytest_cache/`, `*.db`, `*.sqlite3`, and `*.log`. Nothing was staged or committed.

---

## Entry 3: Visitor contact intake with review, consent, and SQLite persistence (2026-11-22)

**Tool:** Claude Code (Anthropic), running in VS Code on Windows 11.

**Developer request:** Implement the first functional workflow: a contact form, a review step
with edit and cancel, required consent, and `POST /api/leads` saving one lead plus one pending
notification job in a single transaction. Include submission-key retry rules, CSRF protection,
and pytest checks on an isolated database. Do not commit.

### Design sources reread

Solution Design Report (Assignment 2): Section 7.3 (intake field rules, persistence),
Table 9 (Lead and NotificationJob fields), Table 10 (Interface I2), Table 11 (T05, T06),
Table 13 (confirmed intake becomes New + Unreviewed with one Pending job), NFR-03, NFR-06,
NFR-10, and NFR-11.

### What the AI did

- Installed in `.venv` only: Flask-WTF 1.3.0 (which brought in WTForms 3.3.2), python-dotenv 1.2.4,
  and pytest 9.2.0 (with its dependencies). Recorded the pinned versions in `requirements.txt`
  and `requirements-dev.txt`.
- Added `app/schema.sql`, `app/db.py`, `app/validation.py`, `app/lead_service.py`, and
  `app/intake.py`, plus the contact, review, submitted, and message templates and their styles.
  Updated `app/__init__.py`, the base layout, and the home page.
- Added `.env.example` (placeholders only), `pytest.ini`, and `tests/` (69 test cases).
- Updated `README.md` with the repository URL and the setup, run, test, and API instructions.

### Design decisions and deviations from the report

| Topic | Report | Implementation and reason |
|---|---|---|
| Where intake appears | A structured form inside the chat (7.3) | A standalone `/contact` page reached from the home page. The chat is not built yet, and the report's development order builds structured intake first. The chat can link to this form later. |
| Temporary intake state | Held in a temporary session (Table 9) | No server-side temporary state. Values travel only in POST form bodies (hidden fields on the review page). This stores nothing before confirmation and keeps details out of URLs, logs, and the client-side Flask session cookie. The 30-minute expiry is enforced through the CSRF token time limit. |
| `agent_id` | Part of the Lead record | The column exists but is NULL. The Agent record arrives with authentication, and inventing a placeholder agent was avoided. |
| Same key, same payload | "Returns the existing ID" (status code not stated) | `200` with the same `lead_id`. A new save returns `201`. |
| Database failure | "Explain that submission was not completed" | `503 save_failed` (JSON), or the review page re-shown with an error and the same key so the retry is safe. |
| `GET /api/leads` | I4 returns `401` without a session | Not built in this step. It returns `405`, so there is still no public listing. |
| Phone length | 7 to 15 digits | Also limited to 30 total characters and a fixed set of formatting characters, so oversized input is rejected (FR-11). |
| Unexpected fields | Not stated | Rejected with `400`, so callers cannot supply server-owned values such as `lead_id` or `contact_status`. |
| Sensitive topic text | "Must avoid sensitive personal details" | A hint on the form only. No automatic detection yet. |
| Consent text | Versioned consent required | Wording `consent-v1` is a developer draft. It states that the request does not schedule a meeting or give advice. **The agent has not approved this wording.** |

### Review corrections made during the session

- The first draft of the CSRF error handler returned JSON for any `/api/` path. Because the
  browser review page also posts to `/api/leads`, a visitor with an expired form would have seen
  raw JSON. It was changed to return JSON only for JSON requests.
- The first draft of the invalid-input test list contained two values that were actually valid
  and removed them with a filter. That was confusing, so the list was rewritten to contain only
  invalid values, and a separate boundary test was added for valid edge values.
- The first live server check returned 404 for the new pages. Port 5000 was already served by a
  separate, older Flask process started at 2:05 PM, which was not started in this session, so it
  was left running. The live check was repeated on port 5001.

### Checks actually performed (2026-11-22)

**Automated tests:** `.\.venv\Scripts\python.exe -m pytest` → **69 passed in 1.72 s**.
Each test uses its own temporary SQLite file, with CSRF protection enabled.

| Area | What the tests check |
|---|---|
| Valid flow | Review → consent → one lead (`New`, `Unreviewed`, consent 1, `consent-v1`, UTC timestamps, versions 1) and one `Pending` job with 0 attempts; consent box starts unchecked; confirmation page does not claim an email was sent |
| Review, edit, cancel | Each saves nothing; Edit keeps values and the submission key; a corrected name is what gets saved |
| Invalid input | 19 invalid field values, tested through both the API and the review step (errors appear beside the field); missing or false consent, wrong consent version, invalid key, extra fields, non-object JSON, and a body over 16 KB; all save nothing |
| Boundary values | 100-character name, 254-character email, 7-digit phone, 200-character topic, `Phone` preference: accepted |
| CSRF | Missing token, forged token, a token from another session, and a form post without a token are rejected with 400 and save nothing |
| Submission key | Identical retries return the same `lead_id` (201, then 200); retries that differ only in surrounding spaces count as identical; changed content gives 409 and the stored row is unchanged; browser double-submit creates one lead |
| Transaction failure | A SQLite trigger forces the job insert to fail after the lead insert; the response is 503 and there are 0 leads and 0 jobs; after the trigger is removed, retrying with the same key gives exactly 1 lead and 1 job |
| Privacy | Fictional contact values do not appear in redirect URLs, captured logs, or the decoded session cookie (which holds only `csrf_token` and `_flashes`) |
| Storage | Database path is outside `static/`; re-running initialization keeps existing rows; `GET /api/leads` returns 405; the app refuses to start without `SECRET_KEY` |

**Test sensitivity check:** In a scratch copy outside the project, three faults were introduced
one at a time and the suite was rerun:
- committing the lead before the job insert: 2 tests failed;
- ignoring changed content for a reused key: 2 tests failed;
- disabling CSRF: 5 tests failed.

The project files were not changed by this check.

**Live server check:** `flask run` on `127.0.0.1:5001`, with a throwaway secret key set only for
that process and a throwaway database outside the project (deleted afterward). Results:
- `/`, `/contact`, and the stylesheet returned 200;
- review returned 200;
- confirm without consent returned 400;
- confirm with consent returned 303 to `/contact/submitted`, and resending the same request returned 303;
- the database held 1 lead (`New`, `Unreviewed`) and 1 `Pending` job;
- `GET /api/leads` returned 405;
- the server log showed only paths and status codes.

**Not checked:**
- appearance in a real browser;
- layout at 375 px and 1440 px widths;
- keyboard-only use and screen-reader behavior;
- loading `SECRET_KEY` from a real `.env` file (none was created);
- concurrent submissions from multiple processes.

### Requirement coverage after this step

No requirement is complete. All entries below are **partial**.

| ID | Progress in this step | Still needed |
|---|---|---|
| FR-05 | Five fields collected and validated (server and browser) on a standalone form | Entry from the chat handoff; checks at both test widths |
| FR-06 | Review, edit, cancel, and unchecked consent; corrections are saved. The developer reported a successful browser walkthrough. | Showing the record to the agent; agent approval of the consent wording |
| FR-07 | One lead with creation time and status `New`; retries return the same ID | "Reload shows the lead" needs the dashboard |
| FR-08 | A `Pending` job is queued with each lead | Email sending, provider status, dashboard link |
| FR-11 | Invalid, oversized, and inconsistent submissions are rejected and the counts stay unchanged | Manual checks; chat input limits |
| FR-12 | Database save failure is rolled back with a clear message and a safe retry | AI and email failure handling |
| NFR-03 | CSRF on writes, secret key outside Git, HttpOnly and SameSite cookies | Agent authentication, password hashing, HTTPS settings in hosting |
| NFR-06 | Saved leads have consent, consent version, timestamp, and `Unreviewed` status | Review versioning when the agent edits |
| NFR-10 | Lead and job in one transaction; forced failure stores neither; repeated keys give one lead | "Failed email never removes a lead" (sender not built) |
| NFR-11 | No server-side temporary intake state; forms expire after 30 minutes | 30-day cleanup of synthetic records |
| NFR-01, NFR-02 | Fictional test data; no sensitive fields requested | Sensitive-text detection; AI prompt exclusion (AI not built) |
| NFR-07 | Labels, errors beside fields, wrapping layout | Measured checks at 375 px and 1440 px and keyboard checks |

Report test scenarios: the automated parts of **T05** (valid, invalid, declined, and abandoned
intake) and **T06** (forced failure and retry) pass. The notification part of T06 ends at the
`Pending` job.

### Developer review

- [x] Developer tried the contact workflow in a browser and reported that everything looked good
      (developer's own report, 2026-11-22; not observed or verified by the AI)
- [ ] Layout measured at 375 px and 1440 px, and keyboard-only use checked (not done)
- [ ] Accessibility audit (not done)
- [ ] Consent wording approved by the agent (not done)
- [x] Changes committed at the developer's request in "Add contact intake with consent and
      SQLite storage", with no Co-Authored-By trailer

The 69 passing tests recorded above are reused for this commit. No application or test code
changed after that run. Between the test run and the commit, only this file and `README.md` were edited.

---

## Entry 4: FAQ assistant, agent login/logout, and dashboard (2026-12-05)

**Tool:** Claude Code (Anthropic), running in VS Code on Windows 11.

**Developer request:** Reuse the contact intake. Build the remaining bounded demo: agent
login/logout, a private dashboard with saved requests and a follow-up status update, and a
small FAQ flow with a handoff to the contact form. If the course requires a working AI
feature, flag it and build the smallest approved-FAQ assistant that meets it. Use fictional
data. Test the normal flow, missing consent, and signed-out access. Update the README.
Leave changes uncommitted.

### Course requirement flagged

The Final Project instructions ask for "a focused **AI-enabled** software prototype". The
assistant was therefore built with a Claude connector (C4) behind the design report's
checks (C2), rather than as a static FAQ only.

### What the AI did

- Confirmed the baseline: the intake saves to SQLite (lead + Pending job in one transaction),
  and `pytest` gave **69 passed**.
- Installed `anthropic==2.17.0` into `.venv` only and pinned it in `requirements.txt`.
- Added `app/auth.py`, `app/dashboard.py`, `app/assistant.py`, `app/ai_connector.py`,
  `app/demo_data.py`, `app/faq_entries.json`, seven new templates, four tables in `schema.sql`
  (all `IF NOT EXISTS`), dashboard functions in `lead_service.py`, and three test files.
- Rewrote `README.md` to describe what runs.

### Design decisions and deviations from the report

| Topic | Report | Implementation and reason |
|---|---|---|
| Handoff routing | C2 routes; the AI proposes intent | Quote, eligibility, advice, and "my policy" questions are caught by fixed patterns **before** any AI call, so NFR-05 does not depend on model behavior. The AI can still choose `handoff`. |
| Sensitive text | Block before AI submission | Pattern screen for emails, long digit runs, SSN/account wording, and health-detail wording. Pattern-based; limits documented. |
| AI failure (I1) | `503` with fixed fallback | `200` with the approved FAQ text as written (`generated_by: approved_text`), because a source-supported answer is still available. |
| Refusal fallback | Not specified | The SDK's server-side model fallback was **not** enabled. A refusal already falls back to approved text, which is safer for this use. |
| Model | External AI API | `claude-opus-5-5` by default (configurable with `ANTHROPIC_MODEL`), effort `low`, structured JSON output, no tools, 15 s timeout, no retries. |
| FAQ approval | Agent-approved, versioned | Entries are developer-written **demo** text marked "awaiting agent approval". Inactive entry `FAQ-099` exists to test exclusion. |
| Logout invalidates session (I3) | Required | Flask's cookie session cannot be deleted on the server, so a per-agent nonce in the database is checked on every request and rotated on logout and password reset. |
| I4/I5 JSON APIs | `GET /api/leads`, `PATCH /api/leads/{id}` | Not built. The dashboard uses HTML forms with the same rules (session, CSRF, row_version, 409 on stale). `GET /api/leads` still returns 405. |
| Review marking, contact edits | Part of FR-09 | Not built in this step. Status changes leave `review_status` unchanged, as the report specifies. |
| Rate limiting | Login and chat | Not built. |

### Corrections made during the session

- The first CLI commands lacked a Flask application context; two new tests failed. Fixed with
  `with_appcontext`. The commands would also have failed when run by hand.
- A first attempt to edit `index.html` and `style.css` in one shell command was malformed and
  changed neither file; it was checked with `git status` and redone with the editor tools.
- The live check showed that `create-agent` hangs on Windows when the password is piped,
  because the hidden prompt reads the console. Interactive use is unaffected; this is
  documented in the README.

### Checks actually performed (2026-12-05)

**Automated tests:** `.\.venv\Scripts\python.exe -m pytest` → **155 passed** (69 existing
intake tests unchanged, plus 86 new). The Claude API is never called in tests.

**Test sensitivity check** (scratch copy outside the project, one fault at a time):
- dashboard list without `login_required`: 9 tests failed;
- handoff screen disabled: 11 tests failed;
- logout nonce check skipped: 2 tests failed.

**Live server check** on `127.0.0.1:5001`, with a throwaway secret key and a throwaway database
outside the project (both deleted afterward), and no API key:
`create-agent` (with `--password`), `seed-demo` twice (3 then 0 added); `/`, `/faq`,
`/assistant`, `/contact`, `/login`, and the stylesheet returned 200; the consultation question
showed `FAQ-001 v1`; the advice question showed the contact button; review 200; send without
consent 400; send with consent 303; visitor `/dashboard` 302; bad login 401; good login 303;
the dashboard listed 4 leads; status update 303; stale resubmission 409; the note appeared in
history; logout 303; `/dashboard` afterward 302; a copy of the pre-logout cookie 302;
`GET /api/leads` 405. The database held 4 leads, 4 jobs, 1 follow-up event, 1 audit row, and
3 response-event rows without question text. The server log held no contact values.

**Not checked:**
- any live call to the Claude API (no key was used);
- appearance in a real browser, widths 375 px and 1440 px, keyboard-only use;
- concurrent requests from multiple processes.

### Developer review

- [x] Developer personally ran the prototype locally and verified the FAQ fallback (stored
      demo FAQ text with source label), the handoff to the contact form, the consent step
      (checked the consent box and submitted successfully), a dashboard follow-up status
      update, and the signed-out redirect from the dashboard (developer's own report,
      2026-12-05; not observed or verified by the AI). That a submission without consent
      saves nothing is verified by the automated tests, not by this manual check.
- [ ] Live AI check with the developer's own API key: **not demonstrated**. No live call to the
      Claude API has been shown to produce an `ai` answer.
- [ ] Email delivery: **not demonstrated** (no sender is built; jobs stay `Pending`)
- [ ] Agent reviewed the demo FAQ wording (none approved yet)
- [ ] Changes committed by the developer (staged for review on 2026-12-05; - [x] I committed and pushed the FAQ assistant and dashboard to main (9990504))

### Follow-up changes after the developer's check (2026-12-05)

- **README wording:** the current FAQ entries are now described as demo FAQs awaiting agent
  approval. Setup, configuration, and start instructions were grouped under a stable
  `## Run locally` heading (anchor `#run-locally`) for linking from the report PDF.
- **FAQ wording:** four demo entries implied that the agent would follow up. They were reworded to
  say only that the request is saved for the agent to review and that no reply or meeting is
  promised: FAQ-002, FAQ-004, FAQ-005, FAQ-006 (each now version 2). The home page sentence
  "The agent will then review the request" was reworded the same way. The developer's manual check
  above used the earlier wording; the automated tests were rerun after the change.
- **Live-path indicator:** no new code. The existing `generated_by` reply field and the
  `check_result` column in `response_events` distinguish a validated model answer (`ai`,
  `ai_passed`) from the stored-FAQ fallback (`approved_text`, `ai_not_configured`,
  `ai_unavailable:<reason>`, `ai_rejected:<reason>`). Documented in the README.
- Added `CONTRIBUTING.md`.
- **License:** the developer chose the MIT License for the project code. `LICENSE` was added
  (copyright 2026 Jose Barbara) and linked from the README.

---

## Entry 5: Local Ollama model for the FAQ assistant (2026-12-05)

**Tool:** Claude Code (Anthropic), running in VS Code on Windows 11.

**Developer report:** with `qwen3:4b-instruct` installed in Ollama, asking
"What happens at an initial consultation?" on `/assistant` gave
`AI unavailable (bad_json); approved text shown.`

**Developer request:** Reproduce it, find the cause in `app/ai_connector.py`, make the smallest
fix (using Ollama's `/api/chat` with `stream: false` and a format schema if needed), keep the
source checks, advice handoff, and FAQ fallback, run the tests, and verify one real local model
response through the Flask app.

### Cause

The Claude connector asks for JSON through the Messages API setting `output_config.format`.
Reached through Ollama's Anthropic-compatible endpoint, that setting is ignored. Reproduced
with the demo question: `stop_reason` was `end_turn`, and the reply was plain prose (a correct
paraphrase of FAQ-001) followed by `source_ids: ["FAQ-001"]`, so `json.loads` failed and the
connector reported `bad_json`. The model's content was usable; only the output format was wrong.

### Change

- `app/ai_connector.py`: new `OllamaConnector`. It calls Ollama's native `/api/chat` with
  `stream: false`, `options.temperature: 0`, the existing system prompt, and the existing
  `OUTPUT_SCHEMA` (`intent`, `answer`, `source_ids`) as `format`. It uses the standard library
  (`urllib`), so no dependency was added. HTTP errors, timeouts, connection failures, a
  `done_reason` other than `stop`, and invalid JSON all raise `AIUnavailable`, so the existing
  fallback applies. JSON parsing was moved into a shared `_parse_candidate` used by both connectors.
- `app/__init__.py`: new optional settings `OLLAMA_MODEL` and `OLLAMA_URL`
  (default `http://127.0.0.1:11434`).
- `app/assistant.py`: `get_connector()` uses Ollama when `OLLAMA_MODEL` is set, otherwise Claude
  when an API key is set, otherwise no AI. The C2 checks (sensitive-detail and handoff screens,
  source-ID check, prohibited content, fallback) are unchanged.
- `tests/conftest.py` forces `OLLAMA_MODEL` off; `tests/test_assistant.py` adds 9 tests with a
  faked HTTP call (request body and endpoint, seven failure cases, and connector selection).
- README and `.env.example`: Ollama setup (`ollama pull qwen3:4b-instruct`,
  `OLLAMA_MODEL=qwen3:4b-instruct`), the demo question, and the live-check result.

### Checks actually performed (2026-12-05)

**Automated tests:** `.\.venv\Scripts\python.exe -m pytest` → **164 passed** (155 earlier tests
plus 9 new). These tests never call a real model or require Ollama to be running.

**Live local-model check (separate from the automated tests).** Ollama 0.40.21 with
`qwen3:4b-instruct`, called with the app's 15-second timeout:

- Two direct connector calls with the demo question each returned schema-valid JSON in about
  3.5 seconds (`intent: answer`, `source_ids: ["FAQ-001"]`) and passed the C2 candidate check.
- Through the Flask app (throwaway server on port 5003, throwaway secret key and database, both
  deleted afterward; the developer's `.env` and `instance/` database were not opened or used for
  this), asking `What happens at an initial consultation?` gave:

  | Item | Result |
  |---|---|
  | Model | `qwen3:4b-instruct\|faq-prompt-v1` |
  | Source | `FAQ-001` v1 |
  | `generated_by` | `ai`; the page label read "AI-phrased from this source" |
  | `check_result` | `ai_passed` (both the API request and the page form) |

- `Which policy is best for my family?` returned `handoff` / `fixed` with `check_result: screen`;
  the model was not called.
- The server log contained no question or answer text and no fallback warnings.

**Who ran it:** the live check was run by the AI assistant, not by the developer. The developer's
own run of the demo question before the fix produced the `bad_json` fallback.

**Not checked:** answer quality across many questions with the local model; a live Claude API
call (still unverified); the developer's own `.env` setting (`OLLAMA_MODEL` must be added by the
developer).

### Developer review

- [ ] Developer added `OLLAMA_MODEL=qwen3:4b-instruct` to `.env` [x] I asked the consultation question in my browser and saw “AI-phrased from this source” for FAQ-001 v1.
- [ ] The Ollama connector and its documentation were committed and pushed to main (f042107).
