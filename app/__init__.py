"""Insurance Agent Client Assistant - Flask application factory.

Early course prototype (CEN 4010). Implemented: home page, approved-FAQ assistant
(with an optional Claude connector), public FAQ page, contact intake (form, review,
consent, SQLite save), single-agent login/logout, and a private dashboard with
follow-up status updates. Email delivery is not implemented.
"""

import os
from datetime import timedelta

from flask import Flask, jsonify, render_template, request
from flask_wtf.csrf import CSRFError, CSRFProtect

from . import db

csrf = CSRFProtect()


def _env_flag(name):
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes"}


def create_app(test_config=None):
    """Create and configure the Flask application."""
    app = Flask(__name__, instance_relative_config=True)

    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY"),
        DATABASE=os.environ.get("DATABASE_PATH")
        or os.path.join(app.instance_path, "leads.sqlite3"),
        MAX_CONTENT_LENGTH=16 * 1024,
        # Review forms expire after 30 minutes idle (NFR-11).
        WTF_CSRF_TIME_LIMIT=30 * 60,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        # Set SESSION_COOKIE_SECURE=1 when served over HTTPS.
        SESSION_COOKIE_SECURE=_env_flag("SESSION_COOKIE_SECURE"),
        # Signed-in agent sessions expire after 30 minutes without a request (NFR-11).
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
        # Optional AI connector (C4). Without a key, the assistant shows approved FAQ text.
        ANTHROPIC_API_KEY=os.environ.get("ANTHROPIC_API_KEY") or None,
        ANTHROPIC_MODEL=os.environ.get("ANTHROPIC_MODEL") or "claude-opus-5-5",
        AI_TIMEOUT_SECONDS=15,
        # Optional local model through Ollama's /api/chat. When set, it is used instead of Claude.
        OLLAMA_MODEL=os.environ.get("OLLAMA_MODEL") or None,
        OLLAMA_URL=os.environ.get("OLLAMA_URL") or "http://127.0.0.1:11434",
    )
    if test_config:
        app.config.update(test_config)

    if not app.config.get("SECRET_KEY"):
        raise RuntimeError(
            "SECRET_KEY is not set. Copy .env.example to .env and set SECRET_KEY "
            "to a long random value (see README.md)."
        )

    db_dir = os.path.dirname(os.path.abspath(app.config["DATABASE"]))
    os.makedirs(db_dir, exist_ok=True)

    csrf.init_app(app)
    db.init_app(app)

    from .assistant import bp as assistant_bp
    from .auth import bp as auth_bp
    from .auth import create_agent_command
    from .dashboard import bp as dashboard_bp
    from .demo_data import seed_demo_command
    from .intake import bp as intake_bp

    app.register_blueprint(intake_bp)
    app.register_blueprint(assistant_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.cli.add_command(create_agent_command)
    app.cli.add_command(seed_demo_command)

    @app.route("/")
    def home():
        return render_template("index.html")

    @app.errorhandler(CSRFError)
    def handle_csrf_error(_err):
        if request.is_json:
            return jsonify(saved=False, error="csrf_failed"), 400
        return (
            render_template(
                "contact_message.html",
                title="Please start again",
                message="This form expired or could not be verified. Nothing was saved. "
                "Please start a new contact request.",
            ),
            400,
        )

    return app
