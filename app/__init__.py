"""Insurance Agent Client Assistant - Flask application factory.

Early course prototype (CEN 4010). Implemented so far: the home page and the
public contact intake workflow (form, review, consent, SQLite save).
Authentication, the agent dashboard, AI chat, and email delivery are later steps.
"""

import os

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

    from .intake import bp as intake_bp

    app.register_blueprint(intake_bp)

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
