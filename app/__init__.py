"""Insurance Agent Client Assistant - Flask application factory.

Early course prototype (CEN 4010). This step serves a single static home page.
Chat, intake, database, authentication, dashboard, AI integration, and
notifications are planned for later steps and are not implemented here.
"""

from flask import Flask, render_template


def create_app():
    """Create and configure the Flask application."""
    app = Flask(__name__)

    @app.route("/")
    def home():
        return render_template("index.html")

    return app
