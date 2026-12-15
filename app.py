"""Aadukalam's public court API and SQLite database initialization."""

import os
import sqlite3
from datetime import date
from pathlib import Path

from flask import Flask, g, jsonify, request
from werkzeug.exceptions import HTTPException
from werkzeug.security import generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = os.environ.get("DATABASE_PATH", str(BASE_DIR / "arena.db"))
APP_ENV = os.environ.get("APP_ENV", "development")
SEED_PASSWORDS = {
    "nandhini@aadukalam.in": "Staff@2026",
    "arun@example.com": "Arun@2026",
    "divya@example.com": "Divya@2026",
    "farhan@example.com": "Farhan@2026",
}

app = Flask(__name__)
app.json.sort_keys = False
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "local-development-key")
app.config["DATABASE_PATH"] = DATABASE_PATH


# AI-assisted database setup based on the assessment's sqlite3-only requirements.
def get_db():
    """Return this request's SQLite connection with foreign keys enabled."""
    if "db" not in g:
        connection = sqlite3.connect(app.config["DATABASE_PATH"])
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        g.db = connection
    return g.db


@app.teardown_appcontext
def close_db(_error=None):
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db(database_path=None):
    """Reset the selected database, seed it, and hash the sample passwords."""
    path = database_path or app.config["DATABASE_PATH"]
    connection = sqlite3.connect(path)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript((BASE_DIR / "schema.sql").read_text(encoding="utf-8"))
        connection.executescript((BASE_DIR / "seed.sql").read_text(encoding="utf-8"))
        for email, password in SEED_PASSWORDS.items():
            connection.execute(
                "UPDATE users SET password_hash = ? WHERE email = ?",
                (generate_password_hash(password), email),
            )
        connection.commit()
    finally:
        connection.close()


# AI-assisted date validation and JSON error responses follow the public API contract.
def valid_iso_date(value):
    if not value:
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except (TypeError, ValueError):
        return False


@app.errorhandler(404)
def not_found(_error):
    return jsonify(error="Not found"), 404


@app.errorhandler(405)
def method_not_allowed(_error):
    return jsonify(error="Method not allowed"), 405


@app.errorhandler(Exception)
def internal_error(error):
    if isinstance(error, HTTPException):
        return jsonify(error=error.description), error.code
    app.logger.exception("Unhandled API error", exc_info=error)
    return jsonify(error="Internal server error"), 500


# AI-assisted public endpoints; SQL values are parameterized and all results are JSON.
@app.get("/api/health")
def health():
    return jsonify(status="ok", env=APP_ENV)


@app.get("/api/courts")
def list_courts():
    sport = request.args.get("sport")
    if sport is None:
        rows = get_db().execute(
            "SELECT id, name, sport, price_per_hour FROM courts "
            "WHERE is_active = 1 ORDER BY id"
        ).fetchall()
    else:
        rows = get_db().execute(
            "SELECT id, name, sport, price_per_hour FROM courts "
            "WHERE is_active = 1 AND sport = ? COLLATE NOCASE ORDER BY id",
            (sport,),
        ).fetchall()
    courts = [dict(row) for row in rows]
    return jsonify(count=len(courts), courts=courts)


@app.get("/api/courts/<int:court_id>")
def get_court(court_id):
    row = get_db().execute(
        "SELECT id, name, sport, price_per_hour FROM courts "
        "WHERE id = ? AND is_active = 1",
        (court_id,),
    ).fetchone()
    if row is None:
        return jsonify(error="Court not found"), 404
    return jsonify(dict(row))


@app.get("/api/courts/<int:court_id>/slots")
def court_slots(court_id):
    if not valid_iso_date(request.args.get("date")):
        return jsonify(
            error="Validation failed",
            details={"date": "A valid date in YYYY-MM-DD format is required"},
        ), 400

    play_date = request.args["date"]
    connection = get_db()
    court = connection.execute(
        "SELECT id FROM courts WHERE id = ? AND is_active = 1", (court_id,)
    ).fetchone()
    if court is None:
        return jsonify(error="Court not found"), 404

    bookings = connection.execute(
        "SELECT start_hour, hours FROM bookings "
        "WHERE court_id = ? AND play_date = ? AND status = 'booked'",
        (court_id, play_date),
    ).fetchall()
    occupied_hours = {
        hour
        for booking in bookings
        for hour in range(booking["start_hour"], booking["start_hour"] + booking["hours"])
    }
    slots = [
        {"hour": hour, "available": hour not in occupied_hours}
        for hour in range(6, 22)
    ]
    return jsonify(court_id=court_id, date=play_date, slots=slots)


if not Path(app.config["DATABASE_PATH"]).exists():
    init_db()


if __name__ == "__main__":
    app.run(debug=False)
