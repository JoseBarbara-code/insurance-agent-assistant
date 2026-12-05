"""Bounded demo path, adapted from report acceptance scenario T01 (no email step).

Visitor: asks a general question -> source-labelled answer -> asks for a recommendation
-> handoff to the contact form -> tries to send without consent (nothing saved) ->
sends with consent. Agent: logs in, sees the request, records a follow-up, logs out,
and can no longer open the dashboard. All data is fictional.
"""

from app.validation import CONSENT_VERSION

from .conftest import VALID_CONTACT, csrf_from, hidden_value


def test_visitor_to_agent_demo_path(app, client, login, counts, fetch_rows):
    # 1. General question answered from an approved (demo) source.
    token = csrf_from(client, "/assistant")
    html = client.post("/assistant", data={
        "message": "What happens at an initial consultation?", "csrf_token": token,
    }).get_data(as_text=True)
    assert "FAQ-001 v1" in html

    # 2. Personal recommendation request is handed off to the contact form.
    html = client.post("/assistant", data={
        "message": "Which policy is best for my family?", "csrf_token": token,
    }).get_data(as_text=True)
    assert "Ask the agent to contact me" in html and 'href="/contact"' in html

    # 3. Contact form -> review.
    form_html = client.get("/contact").get_data(as_text=True)
    token = hidden_value(form_html, "csrf_token")
    key = hidden_value(form_html, "submission_key")
    review = client.post("/contact/review",
                         data=dict(VALID_CONTACT, csrf_token=token, submission_key=key))
    assert review.status_code == 200

    # 4. Missing consent: nothing saved.
    no_consent = client.post("/api/leads", data=dict(
        VALID_CONTACT, csrf_token=token, submission_key=key, consent_version=CONSENT_VERSION))
    assert no_consent.status_code == 400
    assert 'id="consent-error"' in no_consent.get_data(as_text=True)
    assert counts() == (0, 0)

    # 5. With consent: one lead and one pending job.
    sent = client.post("/api/leads", data=dict(
        VALID_CONTACT, csrf_token=token, submission_key=key, consent="true",
        consent_version=CONSENT_VERSION))
    assert sent.status_code == 303
    assert counts() == (1, 1)
    lead_id = fetch_rows("SELECT lead_id FROM leads")[0]["lead_id"]

    # 6. The visitor's browser cannot open the dashboard.
    assert client.get("/dashboard").status_code == 302

    # 7. Agent signs in (separate browser), sees the request, records a follow-up.
    agent = app.test_client()
    assert login(agent).status_code == 303
    dashboard = agent.get("/dashboard").get_data(as_text=True)
    assert VALID_CONTACT["name"] in dashboard
    detail = agent.get(f"/dashboard/leads/{lead_id}").get_data(as_text=True)
    assert VALID_CONTACT["email"] in detail and VALID_CONTACT["phone"].replace("(", "") in detail.replace("(", "")
    update = agent.post(f"/dashboard/leads/{lead_id}/status", data={
        "csrf_token": hidden_value(detail, "csrf_token"),
        "row_version": hidden_value(detail, "row_version"),
        "new_status": "Contacted",
        "channel": "Email",
        "brief_note": "Sent a fictional introductory email.",
        "reason": "",
    })
    assert update.status_code == 303
    assert fetch_rows("SELECT contact_status FROM leads")[0]["contact_status"] == "Contacted"
    assert len(fetch_rows("SELECT * FROM follow_up_events")) == 1

    # 8. Agent logs out; the dashboard is closed again.
    token = csrf_from(agent, "/dashboard")
    assert agent.post("/logout", data={"csrf_token": token}).status_code == 303
    assert agent.get("/dashboard").status_code == 302
