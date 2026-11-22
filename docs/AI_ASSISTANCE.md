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
