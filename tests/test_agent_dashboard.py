"""Agent login/logout and private dashboard (FR-09, FR-10, NFR-03; report test T08).

All leads and credentials are fictional.
"""

import pytest

from app.auth import set_agent_password
from app.demo_data import DEMO_LEADS, seed_demo

from .conftest import AGENT_LOGIN, AGENT_PASSWORD, VALID_CONTACT, csrf_from, hidden_value


def status_form(client, lead_id, **fields):
    html = client.get(f"/dashboard/leads/{lead_id}").get_data(as_text=True)
    data = {
        "csrf_token": hidden_value(html, "csrf_token"),
        "row_version": hidden_value(html, "row_version"),
        "new_status": "Contacted",
        "channel": "Email",
        "brief_note": "",
        "reason": "",
    }
    data.update(fields)
    return client.post(f"/dashboard/leads/{lead_id}/status", data=data)


# ------------------------------------------------------ signed-out access


@pytest.mark.parametrize("path", ["/dashboard", "/dashboard?status=New", "/dashboard/leads/1"])
def test_signed_out_reads_redirect_to_login_without_lead_data(client, make_lead, path):
    make_lead()
    resp = client.get(path)
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/login")
    body = resp.get_data(as_text=True)
    assert VALID_CONTACT["email"] not in body and VALID_CONTACT["name"] not in body


def test_signed_out_status_update_is_denied_and_changes_nothing(client, make_lead, fetch_rows):
    lead_id = make_lead()
    token = csrf_from(client, "/contact")  # a valid CSRF token, but no agent session
    resp = client.post(
        f"/dashboard/leads/{lead_id}/status",
        data={"csrf_token": token, "row_version": "1", "new_status": "Closed", "channel": "None"},
    )
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/login")
    lead = fetch_rows("SELECT contact_status, row_version FROM leads")[0]
    assert lead == {"contact_status": "New", "row_version": 1}
    assert fetch_rows("SELECT COUNT(*) AS n FROM follow_up_events")[0]["n"] == 0


def test_lead_api_still_has_no_public_listing(client, make_lead):
    make_lead()
    assert client.get("/api/leads").status_code == 405


def test_logout_requires_post(client):
    assert client.get("/logout").status_code == 405


# ------------------------------------------------------------------ login


def test_login_page_renders(client):
    resp = client.get("/login")
    assert resp.status_code == 200
    assert 'autocomplete="current-password"' in resp.get_data(as_text=True)


def test_successful_login_opens_dashboard(client, login, make_lead):
    make_lead()
    resp = login(client)
    assert resp.status_code == 303
    assert resp.headers["Location"].endswith("/dashboard")
    page = client.get("/dashboard")
    html = page.get_data(as_text=True)
    assert page.status_code == 200
    assert page.headers["Cache-Control"] == "no-store"
    assert VALID_CONTACT["name"] in html
    assert VALID_CONTACT["discussion_topic"] in html
    assert "Pending (not sent)" in html


@pytest.mark.parametrize(
    "login_value,password",
    [(AGENT_LOGIN, "wrong-password-123"), ("nobody-here", AGENT_PASSWORD), (AGENT_LOGIN, "")],
)
def test_failed_login_is_generic_and_grants_nothing(client, login, login_value, password):
    resp = login(client, password=password, login_value=login_value)
    assert resp.status_code == 401
    assert "The login or password is incorrect." in resp.get_data(as_text=True)
    assert client.get("/dashboard").status_code == 302


def test_login_requires_csrf(client, agent):
    resp = client.post("/login", data={"login": AGENT_LOGIN, "password": AGENT_PASSWORD})
    assert resp.status_code == 400
    assert client.get("/dashboard").status_code == 302


def test_password_is_stored_hashed(agent, fetch_rows):
    row = fetch_rows("SELECT password_hash FROM agents")[0]
    assert AGENT_PASSWORD not in row["password_hash"]
    assert row["password_hash"].startswith(("scrypt:", "pbkdf2:"))


def test_agent_session_is_time_limited(app, client, login):
    login(client)
    assert app.config["PERMANENT_SESSION_LIFETIME"].total_seconds() == 30 * 60
    cookie = client.get_cookie("session")
    assert cookie.expires is not None


# ----------------------------------------------------------------- logout


def test_logout_ends_access_and_old_cookie_cannot_be_replayed(app, client, login):
    login(client)
    stolen = client.get_cookie("session").value
    token = csrf_from(client, "/dashboard")
    resp = client.post("/logout", data={"csrf_token": token})
    assert resp.status_code == 303
    assert client.get("/dashboard").status_code == 302

    replay = app.test_client()
    replay.set_cookie("session", stolen)
    assert replay.get("/dashboard").status_code == 302


def test_password_reset_signs_out_existing_sessions(app, client, login):
    login(client)
    assert client.get("/dashboard").status_code == 200
    set_agent_password(app.config["DATABASE"], AGENT_LOGIN, "a-brand-new-password-456")
    assert client.get("/dashboard").status_code == 302


# ---------------------------------------------------------- status updates


def test_status_update_records_event_and_audit(client, login, make_lead, fetch_rows):
    lead_id = make_lead()
    login(client)
    resp = status_form(client, lead_id, new_status="Contacted", channel="Email",
                       brief_note="Sent an introductory email (fictional).")
    assert resp.status_code == 303

    lead = fetch_rows("SELECT * FROM leads")[0]
    assert lead["contact_status"] == "Contacted"
    assert lead["row_version"] == 2
    # Status-only change keeps contact details' review state and version (report 7.1).
    assert lead["review_status"] == "Unreviewed"
    assert lead["contact_version"] == 1

    event = fetch_rows("SELECT * FROM follow_up_events")[0]
    assert (event["outcome"], event["channel"]) == ("Contacted", "Email")
    assert event["brief_note"] == "Sent an introductory email (fictional)."
    audit = fetch_rows("SELECT * FROM lead_audit")[0]
    assert (audit["old_status"], audit["new_status"], audit["target_version"]) == (
        "New", "Contacted", 2)

    detail = client.get(f"/dashboard/leads/{lead_id}").get_data(as_text=True)
    assert "Follow-up saved." in detail
    assert "Sent an introductory email (fictional)." in detail
    assert f"by {AGENT_LOGIN}" in detail


def test_dashboard_filter_by_status(client, login, make_lead):
    first = make_lead()
    make_lead(name="Second Visitor")
    login(client)
    status_form(client, first, new_status="Contacted")
    contacted = client.get("/dashboard?status=Contacted").get_data(as_text=True)
    assert VALID_CONTACT["name"] in contacted and "Second Visitor" not in contacted
    new = client.get("/dashboard?status=New").get_data(as_text=True)
    assert "Second Visitor" in new and f">{VALID_CONTACT['name']}<" not in new


def test_stale_update_is_rejected_with_409(client, login, make_lead, fetch_rows):
    lead_id = make_lead()
    login(client)
    assert status_form(client, lead_id, row_version="1", new_status="Contacted").status_code == 303
    stale = status_form(client, lead_id, row_version="1", new_status="Closed")
    assert stale.status_code == 409
    assert "changed after you opened it" in stale.get_data(as_text=True)
    assert fetch_rows("SELECT contact_status FROM leads")[0]["contact_status"] == "Contacted"
    assert fetch_rows("SELECT COUNT(*) AS n FROM follow_up_events")[0]["n"] == 1


@pytest.mark.parametrize(
    "steps,expected_status_code,final_status",
    [
        ([{"new_status": "Bogus"}], 400, "New"),
        ([{"new_status": "New"}], 400, "New"),  # same status without a note
        ([{"new_status": "New", "brief_note": "Left a voicemail."}], 303, "New"),
        ([{"new_status": "Closed"}, {"new_status": "Contacted"}], 400, "Closed"),
        ([{"new_status": "Closed"}, {"new_status": "Follow-Up"}], 400, "Closed"),
        ([{"new_status": "Closed"}, {"new_status": "Follow-Up", "reason": "Visitor asked again."}],
         303, "Follow-Up"),
        ([{"new_status": "Contacted"}, {"new_status": "New"}], 400, "Contacted"),
        ([{"channel": "Fax"}], 400, "New"),
        ([{"brief_note": "x" * 301}], 400, "New"),
    ],
)
def test_status_transition_rules(client, login, make_lead, fetch_rows, steps,
                                 expected_status_code, final_status):
    lead_id = make_lead()
    login(client)
    resp = None
    for step in steps:
        resp = status_form(client, lead_id, **step)
    assert resp.status_code == expected_status_code
    assert fetch_rows("SELECT contact_status FROM leads")[0]["contact_status"] == final_status


def test_status_update_requires_csrf(client, login, make_lead, fetch_rows):
    lead_id = make_lead()
    login(client)
    resp = client.post(f"/dashboard/leads/{lead_id}/status",
                       data={"row_version": "1", "new_status": "Contacted", "channel": "Email"})
    assert resp.status_code == 400
    assert fetch_rows("SELECT contact_status FROM leads")[0]["contact_status"] == "New"


def test_missing_lead_returns_404(client, login):
    login(client)
    assert client.get("/dashboard/leads/999").status_code == 404


# ------------------------------------------------------------- CLI commands


def test_create_agent_cli(app, fetch_rows):
    runner = app.test_cli_runner()
    result = runner.invoke(args=["create-agent"],
                           input=f"{AGENT_LOGIN}\n{AGENT_PASSWORD}\n{AGENT_PASSWORD}\n")
    assert result.exit_code == 0, result.output
    assert "Agent account created." in result.output
    assert fetch_rows("SELECT login FROM agents") == [{"login": AGENT_LOGIN}]

    short = runner.invoke(args=["create-agent", "--login", AGENT_LOGIN],
                          input="short\nshort\n")
    assert short.exit_code != 0 and "Password must be" in short.output

    second = runner.invoke(args=["create-agent", "--login", "another-agent"],
                           input=f"{AGENT_PASSWORD}\n{AGENT_PASSWORD}\n")
    assert second.exit_code != 0 and "one agent account" in second.output


def test_seed_demo_is_fictional_and_idempotent(app, fetch_rows):
    assert seed_demo(app.config["DATABASE"]) == len(DEMO_LEADS)
    assert seed_demo(app.config["DATABASE"]) == 0
    rows = fetch_rows("SELECT email, phone, contact_status FROM leads")
    assert len(rows) == len(DEMO_LEADS)
    assert all(r["email"].endswith("@example.com") and "555" in r["phone"] for r in rows)
    assert fetch_rows("SELECT COUNT(*) AS n FROM notification_jobs")[0]["n"] == len(DEMO_LEADS)

    result = app.test_cli_runner().invoke(args=["seed-demo"])
    assert result.exit_code == 0 and "Demo leads added: 0" in result.output
