"""SQLite connection handling and schema initialization."""

import sqlite3

from flask import current_app, g


def connect(path):
    """Open a SQLite connection with explicit transaction control."""
    # isolation_level=None: the lead service issues BEGIN/COMMIT/ROLLBACK itself.
    conn = sqlite3.connect(path, timeout=5, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db():
    """Return the connection for the current request, opening it if needed."""
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db(app):
    """Create any missing tables. Existing tables and rows are left untouched."""
    with app.open_resource("schema.sql", mode="r") as f:
        schema = f.read()
    conn = connect(app.config["DATABASE"])
    try:
        conn.executescript(schema)
    finally:
        conn.close()


def init_app(app):
    app.teardown_appcontext(close_db)
    init_db(app)
