# AI Assistance Log

This file records material AI assistance on the project, how outputs were reviewed or
corrected, and which checks were actually performed. AI output is treated as a
candidate. The developer remains responsible for the code, design decisions, and evidence.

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
