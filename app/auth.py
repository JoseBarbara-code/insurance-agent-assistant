"""C5 Authentication: single-agent login and logout (Interface I3, NFR-03).

- Passwords are stored only as Werkzeug salted hashes (scrypt by default).
- The session cookie holds the agent ID plus a per-agent nonce. Logout rotates the
  nonce in the database, so a copy of an old cookie stops working after logout.
- Agent sessions expire after 30 minutes without a request (PERMANENT_SESSION_LIFETIME).
- Login failures use one generic message and never reveal whether the login exists.
"""

import functools
import hmac
import secrets

import click
from flask import (
    Blueprint,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask.cli import with_appcontext
from werkzeug.security import check_password_hash, generate_password_hash

from .db import connect, get_db
from .lead_service import utc_now

bp = Blueprint("auth", __name__)

LOGIN_MAX = 64
PASSWORD_MAX = 256
PASSWORD_MIN = 12
_GENERIC_FAILURE = "The login or password is incorrect."
# Compared against when the login does not exist, so both failure paths do similar work.
_DUMMY_HASH = generate_password_hash(secrets.token_hex(16))


def _new_nonce():
    return secrets.token_urlsafe(24)


@bp.before_app_request
def load_signed_in_agent():
    g.agent = None
    agent_id = session.get("agent_id")
    if agent_id is None:
        return
    row = get_db().execute(
        "SELECT agent_id, login, session_nonce FROM agents WHERE agent_id = ?", (agent_id,)
    ).fetchone()
    nonce = session.get("agent_nonce")
    if row is not None and isinstance(nonce, str) and hmac.compare_digest(
        row["session_nonce"], nonce
    ):
        g.agent = row
    else:
        session.pop("agent_id", None)
        session.pop("agent_nonce", None)


def login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if g.get("agent") is None:
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapped


@bp.get("/login")
def login():
    if g.get("agent") is not None:
        return redirect(url_for("dashboard.index"))
    return render_template("login.html", error=None, login_value="")


@bp.post("/login")
def login_submit():
    login_value = request.form.get("login", "")
    password = request.form.get("password", "")
    if not (0 < len(login_value) <= LOGIN_MAX and 0 < len(password) <= PASSWORD_MAX):
        return render_template("login.html", error=_GENERIC_FAILURE, login_value=""), 401

    row = get_db().execute(
        "SELECT agent_id, password_hash, session_nonce FROM agents WHERE login = ?",
        (login_value.strip(),),
    ).fetchone()
    valid = check_password_hash(row["password_hash"] if row else _DUMMY_HASH, password)
    if row is None or not valid:
        current_app.logger.warning("Agent login failed.")
        return render_template("login.html", error=_GENERIC_FAILURE, login_value=""), 401

    session.clear()
    session.permanent = True
    session["agent_id"] = row["agent_id"]
    session["agent_nonce"] = row["session_nonce"]
    return redirect(url_for("dashboard.index"), code=303)


@bp.post("/logout")
def logout():
    agent = g.get("agent")
    if agent is not None:
        conn = get_db()
        conn.execute(
            "UPDATE agents SET session_nonce = ? WHERE agent_id = ?",
            (_new_nonce(), agent["agent_id"]),
        )
    session.clear()
    flash("You have been signed out.", "agent")
    return redirect(url_for("auth.login"), code=303)


# ------------------------------------------------------------------ CLI


def set_agent_password(db_path, login_value, password):
    """Create the single agent, or reset its password. Returns 'created' or 'updated'."""
    login_value = login_value.strip()
    if not 3 <= len(login_value) <= LOGIN_MAX:
        raise ValueError(f"Login must be 3 to {LOGIN_MAX} characters.")
    if not PASSWORD_MIN <= len(password) <= PASSWORD_MAX:
        raise ValueError(f"Password must be {PASSWORD_MIN} to {PASSWORD_MAX} characters.")
    conn = connect(db_path)
    try:
        existing = conn.execute("SELECT agent_id, login FROM agents").fetchall()
        others = [r for r in existing if r["login"] != login_value]
        if others:
            raise ValueError(
                "This prototype supports one agent account, and a different login already exists."
            )
        password_hash = generate_password_hash(password)
        if existing:
            conn.execute(
                "UPDATE agents SET password_hash = ?, session_nonce = ? WHERE login = ?",
                (password_hash, _new_nonce(), login_value),
            )
            return "updated"
        conn.execute(
            "INSERT INTO agents (login, password_hash, session_nonce, created_at) "
            "VALUES (?, ?, ?, ?)",
            (login_value, password_hash, _new_nonce(), utc_now()),
        )
        return "created"
    finally:
        conn.close()


@click.command("create-agent")
@with_appcontext
@click.option("--login", "login_value", prompt="Agent login", help="Agent login name.")
@click.password_option("--password", prompt="Agent password",
                       help="Prompted with hidden input if omitted.")
def create_agent_command(login_value, password):
    """Create the single agent account, or reset its password."""
    try:
        outcome = set_agent_password(current_app.config["DATABASE"], login_value, password)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from None
    click.echo(f"Agent account {outcome}.")
