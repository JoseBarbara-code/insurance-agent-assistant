# Contributing

This repository is an individual CEN 4010 course project. It is maintained by its author,
and outside contributions are not expected while the course is running. Issues that report a
defect or a documentation error are welcome.

## Before you change anything

1. Follow [Run locally](README.md#run-locally) to set up the project.
2. Run the test suite and confirm it passes before you start:

   ```powershell
   .\.venv\Scripts\python.exe -m pytest
   ```

## Rules for every change

- **Fictional data only.** Use `example.com` email addresses and `555` phone numbers. Never add
  real names, contact details, or personal, medical, or financial information to code, tests,
  fixtures, screenshots, or issues.
- **No secrets in Git.** Never commit `.env`, API keys, passwords, or database files
  (`instance/`, `*.sqlite3`). Add new settings to `.env.example` with placeholder values only.
- **Keep the controls.** Changes must not weaken CSRF protection, consent before saving,
  login checks on the dashboard, or the rule that contact details never go to the AI service.
- **FAQ content needs agent approval.** The entries in `app/faq_entries.json` are demo text.
  Do not present new or changed entries as approved. When wording changes, increment that
  entry's `version` and rerun the tests.
- **AI changes need tests.** Changes to the prompt, model, or answer checks must keep the
  handoff, sensitive-detail, and fallback tests in `tests/test_assistant.py` passing. Do not
  call the live Claude API from the test suite.

## Making a change

1. Create a branch from `main`.
2. Keep the change small and focused. Add or update tests in `tests/` for the behavior you change.
3. Run `pytest`, and walk through the affected pages locally if the change touches the interface.
4. Update `README.md` when setup, configuration, routes, or known limitations change.
5. Record material AI assistance in `docs/AI_ASSISTANCE.md`: what was generated, what you
   reviewed or changed, and what you actually checked.
6. Open a pull request that describes the change, the requirement IDs it affects (for example
   FR-09 or NFR-05), and the test results.
